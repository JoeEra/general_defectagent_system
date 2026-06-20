from __future__ import annotations

from fastapi import APIRouter

from .endpoints import agents, audit, datasets, health, inference, memory, models, projects, reports, review, training

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(training.router, prefix="/training", tags=["training"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(inference.router, prefix="/inference", tags=["inference"])
api_router.include_router(review.router, prefix="/review", tags=["review"])
api_router.include_router(memory.router, prefix="/memory", tags=["memory"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(agents.router, prefix="/agents", tags=["agents"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])

