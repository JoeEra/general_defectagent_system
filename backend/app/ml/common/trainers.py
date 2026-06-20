from __future__ import annotations

from typing import Protocol

from app.schemas.model_registry import ModelVersion
from app.schemas.training import TrainingRun


class BaseTrainer(Protocol):
    def prepare(self, training_run: TrainingRun) -> None: ...

    def train(self, training_run: TrainingRun) -> TrainingRun: ...

    def evaluate(self, training_run: TrainingRun) -> dict[str, float]: ...

    def export(self, training_run: TrainingRun) -> ModelVersion: ...

