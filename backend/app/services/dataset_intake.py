from __future__ import annotations

from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from app.schemas.dataset import (
    DatasetIntakeAnalysis,
    DatasetIntakeOption,
    DatasetUploadResponse,
    LabelMapping,
)
from app.schemas.enums import TaskType

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


class DatasetIntakeAgent:
    """Deterministic first-pass dataset analyst.

    It deliberately analyses only names and folder structure.  This keeps the
    intake decision fast, explainable, and safe before a dataset is registered.
    A future LLM adapter can enrich the same response without changing its API.
    """

    def analyze(self, upload: DatasetUploadResponse, upload_dir: Path) -> DatasetIntakeAnalysis:
        paths = self._relative_paths(upload.source_uri, upload_dir)
        parts = [tuple(path.parts) for path in paths]
        image_paths = [path for path in paths if path.suffix.lower() in IMAGE_SUFFIXES]
        names = {part.lower() for path in parts for part in path}
        roots = self._candidate_roots(parts)
        evidence = [f"共接收 {upload.file_count} 个文件，其中识别到 {len(image_paths)} 个图片文件。"]
        warnings: list[str] = []
        if not image_paths:
            warnings.append("未识别到常见图片文件；请确认上传的是视觉质检数据集。")

        if "images" in names and "labels" in names:
            return self._detection(upload, image_paths, evidence, warnings)
        if "images" in names and "masks" in names:
            return self._segmentation(upload, image_paths, evidence, warnings)
        if "good" in names and ("train" in names or len(image_paths) > 0):
            return self._anomaly(upload, image_paths, evidence, warnings)
        return self._classification(upload, image_paths, roots, evidence, warnings)

    def _relative_paths(self, source_uri: str, upload_dir: Path) -> list[Path]:
        source = Path(source_uri)
        if source.suffix.lower() == ".zip" and source.exists():
            with ZipFile(source) as archive:
                return [Path(name) for name in archive.namelist() if not name.endswith("/")]
        root = source if source.exists() and source.is_dir() else upload_dir
        return [path.relative_to(root) for path in root.rglob("*") if path.is_file()]

    @staticmethod
    def _candidate_roots(parts: list[tuple[str, ...]]) -> Counter[str]:
        roots: Counter[str] = Counter()
        for path in parts:
            if len(path) >= 2 and Path(path[-1]).suffix.lower() in IMAGE_SUFFIXES:
                parent = path[-2]
                if parent.lower() not in {"images", "labels", "masks", "train", "val", "test"}:
                    roots[parent] += 1
        return roots

    @staticmethod
    def _analysis(
        upload: DatasetUploadResponse,
        structure: str,
        evidence: list[str],
        warnings: list[str],
        options: list[DatasetIntakeOption],
    ) -> DatasetIntakeAnalysis:
        return DatasetIntakeAnalysis(
            source_uri=upload.source_uri,
            file_count=upload.file_count,
            total_bytes=upload.total_bytes,
            source="local-rule",
            detected_structure=structure,
            evidence=evidence,
            warnings=warnings,
            options=options[:3],
        )

    def _detection(self, upload: DatasetUploadResponse, images: list[Path], evidence: list[str], warnings: list[str]) -> DatasetIntakeAnalysis:
        evidence.extend(["发现 images 与 labels 目录。", "图片与 TXT 标注文件将按同名关系进行检查。"])
        return self._analysis(upload, "yolo_detection", evidence, warnings, [
            DatasetIntakeOption(
                option_id="yolo_detection",
                title="目标检测（YOLO 标注）",
                summary="识别图片和同名 TXT 标注文件，适用于定位缺陷位置。",
                task_type=TaskType.detection,
                label_mode="label_code",
                confidence=0.96,
                recommended=True,
                reasons=["目录结构符合 images + labels 约定", f"发现 {len(images)} 张图片"],
            )
        ])

    def _segmentation(self, upload: DatasetUploadResponse, images: list[Path], evidence: list[str], warnings: list[str]) -> DatasetIntakeAnalysis:
        evidence.extend(["发现 images 与 masks 目录。", "系统将检查掩膜与图片的同名对应关系。"])
        return self._analysis(upload, "image_mask_segmentation", evidence, warnings, [
            DatasetIntakeOption(
                option_id="mask_segmentation",
                title="缺陷分割（掩膜标注）",
                summary="使用掩膜精确标出缺陷区域，适用于面积、轮廓等精细质检。",
                task_type=TaskType.segmentation,
                label_mode="label_code",
                confidence=0.95,
                recommended=True,
                reasons=["目录结构符合 images + masks 约定", f"发现 {len(images)} 张图片"],
            )
        ])

    def _anomaly(self, upload: DatasetUploadResponse, images: list[Path], evidence: list[str], warnings: list[str]) -> DatasetIntakeAnalysis:
        evidence.append("发现 good 正常样本目录，符合异常检测的常见数据组织方式。")
        return self._analysis(upload, "anomaly_folder", evidence, warnings, [
            DatasetIntakeOption(
                option_id="anomaly_detection",
                title="异常检测",
                summary="以正常样本为主训练，识别偏离正常外观的产品。",
                task_type=TaskType.anomaly_detection,
                label_mode="directory_name",
                confidence=0.88,
                recommended=True,
                labels=["good", "anomaly"],
                reasons=["发现 good 正常样本目录", f"发现 {len(images)} 张图片"],
            )
        ])

    def _classification(self, upload: DatasetUploadResponse, images: list[Path], roots: Counter[str], evidence: list[str], warnings: list[str]) -> DatasetIntakeAnalysis:
        labels = [name for name, _ in roots.most_common()]
        if labels:
            evidence.append(f"从图片所在目录识别到 {len(labels)} 个候选类别：{'、'.join(labels[:6])}。")
        else:
            warnings.append("未发现明确的类别目录，系统将按单类数据接入并建议后续补充标签。")
        recommended = DatasetIntakeOption(
            option_id="folder_classification",
            title="图像分类（按文件夹识别类别）",
            summary="将图片所在的文件夹名称作为缺陷类别，适用于一张图片对应一个类别。",
            task_type=TaskType.classification,
            label_mode="directory_name",
            confidence=0.9 if len(labels) >= 2 else 0.62,
            recommended=True,
            labels=labels,
            label_map=[LabelMapping(code=f"D{index:02d}", name=name) for index, name in enumerate(labels, start=1)],
            reasons=["未发现检测框或掩膜标注", "图片分布在多个类别目录" if len(labels) >= 2 else "未发现结构化标注文件"],
        )
        options = [recommended]
        if labels and all(self._looks_like_code(label) for label in labels):
            options.append(DatasetIntakeOption(
                option_id="folder_label_codes",
                title="图像分类（保留文件夹代号）",
                summary="将 A01、NG 等目录名称直接作为输出标签，之后可补充业务名称。",
                task_type=TaskType.classification,
                label_mode="label_code",
                confidence=0.72,
                labels=labels,
                reasons=["目录名称更像标签代号", "适合已有企业编码体系的数据集"],
            ))
        return self._analysis(upload, "folder_classification", evidence, warnings, options)

    @staticmethod
    def _looks_like_code(value: str) -> bool:
        normalized = value.replace("_", "").replace("-", "")
        return len(normalized) <= 6 and normalized.isascii() and any(char.isdigit() for char in normalized)
