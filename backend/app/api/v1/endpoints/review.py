from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import ReviewRepository
from app.db.session import get_db
from app.schemas.review import ReviewDecision, ReviewDecisionCreate, ReviewTask

router = APIRouter()


@router.get("/tasks", response_model=list[ReviewTask])
def list_review_tasks(
    project_id: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[ReviewTask]:
    return ReviewRepository(db).list(project_id, status)


@router.get("/tasks/{review_task_id}", response_model=ReviewTask)
def get_review_task(review_task_id: str, db: Session = Depends(get_db)) -> ReviewTask:
    return ReviewRepository(db).get(review_task_id)


@router.delete("/tasks/{review_task_id}")
def delete_review_task(review_task_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return ReviewRepository(db).delete(review_task_id)


@router.post("/tasks/{review_task_id}/decision", response_model=ReviewDecision)
def submit_review_decision(
    review_task_id: str,
    request: ReviewDecisionCreate,
    db: Session = Depends(get_db),
) -> ReviewDecision:
    return ReviewRepository(db).decide(review_task_id, request)
