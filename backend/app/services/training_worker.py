from __future__ import annotations

import threading
from pathlib import Path

from app.db.models import DatasetVersionModel, TrainingPlanModel, TrainingRunModel
from app.db.session import SessionLocal
from app.ml.training_runtime import TrainingCancelled, TrainingRuntime
from app.schemas.enums import TrainingRunStatus
from app.schemas.model_registry import ModelImportRequest


class TrainingJobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancel_events: dict[str, threading.Event] = {}

    def start(self, training_run_id: str) -> None:
        with self._lock:
            if training_run_id not in self._cancel_events:
                self._cancel_events[training_run_id] = threading.Event()
        thread = threading.Thread(target=self._run, args=(training_run_id,), daemon=True)
        thread.start()

    def cancel(self, training_run_id: str) -> None:
        with self._lock:
            event = self._cancel_events.get(training_run_id)
            if event:
                event.set()

    def _event(self, training_run_id: str) -> threading.Event:
        with self._lock:
            return self._cancel_events.setdefault(training_run_id, threading.Event())

    def _cleanup(self, training_run_id: str) -> None:
        with self._lock:
            self._cancel_events.pop(training_run_id, None)

    def _run(self, training_run_id: str) -> None:
        from app.db.repositories import DatasetRepository, ModelRegistryRepository, TrainingPlanRepository

        event = self._event(training_run_id)
        db = SessionLocal()
        try:
            run = db.get(TrainingRunModel, training_run_id)
            if not run:
                return
            plan_model = db.get(TrainingPlanModel, run.training_plan_id)
            dataset_model = db.get(DatasetVersionModel, run.dataset_version_id)
            if not plan_model or not dataset_model:
                run.status = TrainingRunStatus.failed.value
                run.error_message = "训练方案或数据集不存在。"
                db.commit()
                return

            plan = TrainingPlanRepository(db)._to_schema(plan_model)
            dataset_root, prepare_logs = DatasetRepository(db).prepare_for_training(
                run.dataset_version_id,
                run.training_run_id,
                plan.task_type,
            )
            run.status = TrainingRunStatus.running.value
            run.progress = 0.05
            epochs = plan.hyperparameters.get("epochs", "-")
            batch_size = plan.hyperparameters.get("batch_size", "-")
            image_size = plan.hyperparameters.get("image_size", "-")
            run.logs = [
                *run.logs,
                *prepare_logs,
                f"后台训练已启动，将按方案执行：epochs={epochs}, batch_size={batch_size}, image_size={image_size}。",
            ]
            db.commit()

            def progress(value: float, message: str) -> None:
                current = db.get(TrainingRunModel, training_run_id)
                if not current or current.status == TrainingRunStatus.cancelled.value:
                    event.set()
                    return
                current.progress = min(max(value, 0.0), 0.95)
                current.logs = [*current.logs, message]
                db.commit()

            artifact, metrics, manifest, logs = TrainingRuntime().run(
                run_id=training_run_id,
                dataset_root=dataset_root,
                task_type=plan.task_type,
                plan=plan,
                progress_callback=progress,
                should_stop=event.is_set,
            )
            run = db.get(TrainingRunModel, training_run_id)
            if not run:
                return
            if event.is_set():
                run.status = TrainingRunStatus.cancelled.value
                run.logs = [*run.logs, "训练已终止。"]
                db.commit()
                return

            run.status = TrainingRunStatus.registering.value
            run.progress = 0.95
            run.logs = [*run.logs, *logs]
            run.metrics = metrics
            model = ModelRegistryRepository(db).create_from_training(
                project_id=run.project_id,
                training_run_id=run.training_run_id,
                request=ModelImportRequest(
                    project_id=run.project_id,
                    name=plan.recommended_models[0].name,
                    version=run.training_run_id,
                    task_type=plan.task_type,
                    framework=str(manifest.get("model", {}).get("framework", "torchvision")),
                    artifact_uri=str(artifact),
                    manifest=manifest,
                    metrics=metrics,
                ),
            )
            run.status = TrainingRunStatus.succeeded.value
            run.progress = 1.0
            run.artifact_uri = str(artifact)
            run.model_version_id = model.model_version_id
            run.logs = [*run.logs, "训练完成并注册候选模型。"]
            db.commit()
        except TrainingCancelled as exc:
            run = db.get(TrainingRunModel, training_run_id)
            if run:
                run.status = TrainingRunStatus.cancelled.value
                run.progress = 1.0
                run.logs = [*run.logs, str(exc)]
                db.commit()
        except Exception as exc:
            run = db.get(TrainingRunModel, training_run_id)
            if run:
                run.status = TrainingRunStatus.failed.value
                run.progress = 1.0
                run.error_message = str(exc)
                run.logs = [*run.logs, f"训练失败: {exc}"]
                db.commit()
        finally:
            db.close()
            self._cleanup(training_run_id)


training_job_manager = TrainingJobManager()
