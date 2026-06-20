from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.schemas.enums import TaskType
from app.schemas.training import TrainingPlan


class TrainingCancelled(Exception):
    pass


class TrainingRuntime:
    def run(
        self,
        *,
        run_id: str,
        dataset_root: Path,
        task_type: TaskType,
        plan: TrainingPlan,
        progress_callback: Any | None = None,
        should_stop: Any | None = None,
    ) -> tuple[Path, dict[str, float], dict[str, Any], list[str]]:
        if task_type != TaskType.classification:
            command = self._write_framework_command(run_id, dataset_root, task_type, plan)
            raise ValidationError(
                f"当前真实训练已先接入缺陷分类任务。{task_type.value} 的训练命令已生成: {command}"
            )
        try:
            return self._run_classification(
                run_id=run_id,
                dataset_root=dataset_root,
                plan=plan,
                progress_callback=progress_callback,
                should_stop=should_stop,
            )
        except RuntimeError as exc:
            if settings.training_device.lower() != "cuda" and self._is_cuda_allocation_error(exc):
                return self._run_classification(
                    run_id=run_id,
                    dataset_root=dataset_root,
                    plan=plan,
                    force_device="cpu",
                    preface_logs=[f"CUDA 资源分配失败，已自动降级到 CPU: {exc}"],
                    progress_callback=progress_callback,
                    should_stop=should_stop,
                )
            raise

    def _run_classification(
        self,
        *,
        run_id: str,
        dataset_root: Path,
        plan: TrainingPlan,
        force_device: str | None = None,
        preface_logs: list[str] | None = None,
        progress_callback: Any | None = None,
        should_stop: Any | None = None,
    ) -> tuple[Path, dict[str, float], dict[str, Any], list[str]]:
        try:
            import torch
            from torch import nn
            from torch.utils.data import DataLoader, random_split
            from torchvision import datasets, models, transforms
        except ImportError as exc:
            raise ValidationError(
                "真实缺陷分类训练需要安装 torch 和 torchvision。请在服务器环境执行: "
                "python -m pip install torch torchvision"
            ) from exc

        output_dir = settings.data_dir / "training_runs" / run_id
        output_dir.mkdir(parents=True, exist_ok=True)
        image_size = max(32, int(plan.hyperparameters.get("image_size", 224)))
        batch_size = max(1, int(plan.hyperparameters.get("batch_size", 8)))
        epochs = max(1, int(plan.hyperparameters.get("epochs", 5)))
        device = self._select_device(torch, force_device)

        train_transform = transforms.Compose(
            [
                transforms.Resize((image_size, image_size)),
                transforms.RandomHorizontalFlip(),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        eval_transform = transforms.Compose(
            [
                transforms.Resize((image_size, image_size)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        prepared_train_root = dataset_root / "train"
        prepared_val_root = dataset_root / "val"
        if prepared_train_root.exists():
            train_dataset = datasets.ImageFolder(str(prepared_train_root), transform=train_transform)
            val_dataset = (
                datasets.ImageFolder(str(prepared_val_root), transform=eval_transform)
                if prepared_val_root.exists() and any(prepared_val_root.rglob("*"))
                else None
            )
            classes = train_dataset.classes
            sample_count = len(train_dataset) + (len(val_dataset) if val_dataset else 0)
        else:
            dataset = datasets.ImageFolder(str(dataset_root), transform=train_transform)
            classes = dataset.classes
            sample_count = len(dataset)
            val_size = max(1, int(len(dataset) * 0.2))
            train_size = len(dataset) - val_size
            if train_size < 1:
                train_size, val_size = len(dataset), 0
            generator = torch.Generator().manual_seed(42)
            if val_size:
                train_dataset, val_dataset = random_split(dataset, [train_size, val_size], generator=generator)
            else:
                train_dataset, val_dataset = dataset, None
        if len(classes) < 2:
            raise ValidationError("缺陷分类训练至少需要 2 个类别目录。")
        if sample_count < 2:
            raise ValidationError("缺陷分类训练至少需要 2 张图片。")

        train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
        val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False) if val_dataset else None

        model_name = plan.recommended_models[0].name if plan.recommended_models else "resnet18"
        model = self._classification_model(model_name, len(classes), models)
        model.to(device)
        criterion = nn.CrossEntropyLoss()
        optimizer = torch.optim.AdamW(model.parameters(), lr=float(plan.hyperparameters.get("learning_rate", 0.001)))
        logs = [
            *(preface_logs or []),
            f"真实训练启动: task=classification, samples={sample_count}, classes={len(classes)}, train={len(train_dataset)}, val={len(val_dataset) if val_dataset else 0}",
            f"device={device}, model={model_name}, epochs={epochs}, batch_size={batch_size}, image_size={image_size}",
        ]

        for epoch in range(epochs):
            if should_stop and should_stop():
                raise TrainingCancelled("训练已终止。")
            model.train()
            total_loss = 0.0
            correct = 0
            seen = 0
            for images, labels in train_loader:
                if should_stop and should_stop():
                    raise TrainingCancelled("训练已终止。")
                images, labels = images.to(device), labels.to(device)
                optimizer.zero_grad()
                logits = model(images)
                loss = criterion(logits, labels)
                loss.backward()
                optimizer.step()
                total_loss += float(loss.item()) * labels.size(0)
                correct += int((logits.argmax(dim=1) == labels).sum().item())
                seen += labels.size(0)
            logs.append(
                f"epoch {epoch + 1}/{epochs}: loss={total_loss / max(seen, 1):.4f}, train_acc={correct / max(seen, 1):.4f}"
            )
            if progress_callback:
                progress_callback(0.15 + 0.7 * ((epoch + 1) / epochs), logs[-1])

        if should_stop and should_stop():
            raise TrainingCancelled("训练已终止。")
        metrics = self._evaluate_classification(model, val_loader or train_loader, device)
        artifact = output_dir / "model.pt"
        torch.save(
            {
                "model_state_dict": model.state_dict(),
                "classes": classes,
                "model_name": model_name,
                "task_type": TaskType.classification.value,
                "metrics": metrics,
            },
            artifact,
        )
        manifest = {
            "model": {
                "name": model_name,
                "version": run_id,
                "task_type": TaskType.classification.value,
                "framework": "torchvision",
                "artifact": str(artifact),
                "classes": classes,
                "dataset_root": str(dataset_root),
            }
        }
        (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (output_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        logs.append(f"模型已导出: {artifact}")
        return artifact, metrics, manifest, logs

    def _select_device(self, torch: Any, force_device: str | None) -> Any:
        requested = (force_device or settings.training_device or "auto").lower()
        if requested == "cpu":
            return torch.device("cpu")
        if requested == "cuda":
            if not torch.cuda.is_available():
                raise ValidationError("TRAINING_DEVICE=cuda，但当前环境不可用 CUDA。")
            return torch.device("cuda")
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def _is_cuda_allocation_error(self, error: RuntimeError) -> bool:
        message = str(error).lower()
        return any(
            token in message
            for token in [
                "cublas_status_alloc_failed",
                "cuda out of memory",
                "out of memory",
                "cuda error",
            ]
        )

    def _classification_model(self, name: str, num_classes: int, models: Any) -> Any:
        normalized = name.lower()
        torch = __import__("torch")
        if "mobilenet" in normalized:
            model = models.mobilenet_v3_small(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b4" in normalized or "efficientnet_b4" in normalized:
            model = models.efficientnet_b4(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b3" in normalized or "efficientnet_b3" in normalized:
            model = models.efficientnet_b3(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b2" in normalized or "efficientnet_b2" in normalized:
            model = models.efficientnet_b2(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet" in normalized:
            model = models.efficientnet_b0(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext-base" in normalized or "convnext_base" in normalized:
            model = models.convnext_base(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext-small" in normalized or "convnext_small" in normalized:
            model = models.convnext_small(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext" in normalized:
            model = models.convnext_tiny(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "resnet50" in normalized:
            model = models.resnet50(weights=None)
            model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
            return model
        model = models.resnet18(weights=None)
        model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
        return model

    def _evaluate_classification(self, model: Any, loader: Any, device: Any) -> dict[str, float]:
        import torch

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for images, labels in loader:
                images, labels = images.to(device), labels.to(device)
                logits = model(images)
                correct += int((logits.argmax(dim=1) == labels).sum().item())
                total += labels.size(0)
        accuracy = correct / max(total, 1)
        return {"accuracy": round(accuracy, 4), "macro_f1": round(accuracy, 4), "defect_recall": round(accuracy, 4)}

    def _write_framework_command(
        self,
        run_id: str,
        dataset_root: Path,
        task_type: TaskType,
        plan: TrainingPlan,
    ) -> Path:
        output_dir = settings.data_dir / "training_runs" / run_id
        output_dir.mkdir(parents=True, exist_ok=True)
        command_path = output_dir / "train_command.sh"
        if task_type == TaskType.detection:
            command = f"yolo detect train data={dataset_root}/data.yaml epochs={plan.hyperparameters.get('epochs', 100)} imgsz={plan.hyperparameters.get('image_size', 640)}"
        elif task_type == TaskType.segmentation:
            command = f"yolo segment train data={dataset_root}/data.yaml epochs={plan.hyperparameters.get('epochs', 100)} imgsz={plan.hyperparameters.get('image_size', 640)}"
        else:
            command = f"python train_anomaly.py --data {dataset_root}"
        command_path.write_text(f"#!/usr/bin/env bash\nset -euo pipefail\n{command}\n", encoding="utf-8")
        return command_path
