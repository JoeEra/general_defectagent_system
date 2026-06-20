from __future__ import annotations

from pathlib import Path
import zipfile

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db import models  # noqa: F401
from app.db.repositories import DatasetRepository, ProjectRepository
from app.schemas.dataset import DatasetVersionCreate
from app.schemas.enums import TaskType
from app.schemas.project import ProjectCreate


def test_project_and_dataset_repositories_use_database(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'platform.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    dataset_root = tmp_path / "dataset"
    (dataset_root / "scratch").mkdir(parents=True)
    (dataset_root / "scratch" / "a.jpg").write_bytes(b"fake-a")
    (dataset_root / "OK").mkdir()
    (dataset_root / "OK" / "b.jpg").write_bytes(b"fake-b")

    with SessionLocal() as session:
        projects = ProjectRepository(session)
        datasets = DatasetRepository(session)

        project = projects.create(
            ProjectCreate(
                name="db-demo",
                task_type=TaskType.detection,
                labels=["scratch", "OK"],
            )
        )
        assert projects.get(project.project_id).name == "db-demo"

        dataset = datasets.create(
            DatasetVersionCreate(
                project_id=project.project_id,
                name="v1",
                source_uri=str(dataset_root),
                task_type=TaskType.detection,
                labels=project.labels,
            )
        )
        report = datasets.validate(dataset.dataset_version_id)
        assert report.total_images == 2
        assert report.class_distribution["scratch"] == 1

        profile = datasets.profile(dataset.dataset_version_id)
        assert profile.dataset_size == 2
        assert profile.num_classes == 2


def test_dataset_repository_validates_zip_dataset(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'zip-platform.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    archive_path = tmp_path / "dataset.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("scratch/a.jpg", b"fake-a")
        archive.writestr("OK/b.jpg", b"fake-b")

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="zip-demo", task_type=TaskType.detection, labels=["scratch", "OK"])
        )
        datasets = DatasetRepository(session)
        dataset = datasets.create(
            DatasetVersionCreate(
                project_id=project.project_id,
                name="zip-v1",
                source_uri=str(archive_path),
                task_type=TaskType.detection,
                labels=project.labels,
            )
        )

        report = datasets.validate(dataset.dataset_version_id)

        assert report.detected_format == "zip_folder_classification"
        assert report.total_images == 2
        assert Path(report.manifest_uri or "").exists()
