from app.schemas.dataset import DatasetUploadResponse
from app.services.dataset_intake import DatasetIntakeAgent


def test_dataset_intake_detects_folder_classification(tmp_path):
    root = tmp_path / "dataset"
    for label in ("scratch", "normal"):
        image = root / label / f"{label}.jpg"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"not-a-real-image")

    result = DatasetIntakeAgent().analyze(
        DatasetUploadResponse(source_uri=str(root), file_count=2, total_bytes=32),
        tmp_path,
    )

    assert result.detected_structure == "folder_classification"
    assert result.options[0].task_type == "classification"
    assert result.options[0].label_mode == "directory_name"
    assert set(result.options[0].labels) == {"normal", "scratch"}


def test_dataset_intake_detects_yolo_layout(tmp_path):
    root = tmp_path / "dataset"
    (root / "images").mkdir(parents=True)
    (root / "labels").mkdir(parents=True)
    (root / "images" / "sample.jpg").write_bytes(b"not-a-real-image")
    (root / "labels" / "sample.txt").write_text("0 0.5 0.5 0.2 0.2", encoding="utf-8")

    result = DatasetIntakeAgent().analyze(
        DatasetUploadResponse(source_uri=str(root), file_count=2, total_bytes=40),
        tmp_path,
    )

    assert result.detected_structure == "yolo_detection"
    assert result.options[0].task_type == "detection"
    assert result.options[0].recommended is True
