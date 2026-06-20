from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    pass


class TaskType(StrEnum):
    classification = "classification"
    detection = "detection"
    segmentation = "segmentation"
    anomaly_detection = "anomaly_detection"


class LatencyMode(StrEnum):
    speed_first = "speed_first"
    balanced = "balanced"
    quality_first = "quality_first"


class BusinessPriority(StrEnum):
    speed = "speed"
    balanced = "balanced"
    quality = "quality"


class TrainingRunStatus(StrEnum):
    pending = "pending"
    validating_dataset = "validating_dataset"
    planning = "planning"
    queued = "queued"
    running = "running"
    evaluating = "evaluating"
    registering = "registering"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


class ModelStage(StrEnum):
    imported = "imported"
    candidate = "candidate"
    staging = "staging"
    champion = "champion"
    archived = "archived"
    rejected = "rejected"


class InferenceJobStatus(StrEnum):
    pending = "pending"
    queued = "queued"
    running = "running"
    routing = "routing"
    waiting_review = "waiting_review"
    succeeded = "succeeded"
    partially_failed = "partially_failed"
    failed = "failed"
    cancelled = "cancelled"


class RoutingDecision(StrEnum):
    accept = "accept"
    call_big_model = "call_big_model"
    create_review_task = "create_review_task"
    create_alert = "create_alert"


class InspectionDecision(StrEnum):
    OK = "OK"
    NG = "NG"
    UNCERTAIN = "UNCERTAIN"


class ReviewStatus(StrEnum):
    pending = "pending"
    assigned = "assigned"
    in_progress = "in_progress"
    resolved = "resolved"
    escalated = "escalated"
    rejected = "rejected"


class ReviewDecisionType(StrEnum):
    confirm = "confirm"
    modify_label = "modify_label"
    modify_bbox = "modify_bbox"
    modify_mask = "modify_mask"
    mark_new_defect = "mark_new_defect"
    modify_severity = "modify_severity"
    reject_prediction = "reject_prediction"
    needs_arbitration = "needs_arbitration"


class MemoryType(StrEnum):
    case_memory = "case_memory"
    rule_memory = "rule_memory"
    failure_memory = "failure_memory"
    threshold_memory = "threshold_memory"
    report_preference = "report_preference"
    drift_memory = "drift_memory"
    root_cause_memory = "root_cause_memory"


class ReportJobStatus(StrEnum):
    pending = "pending"
    querying = "querying"
    generating_charts = "generating_charts"
    composing = "composing"
    exporting = "exporting"
    succeeded = "succeeded"
    failed = "failed"

