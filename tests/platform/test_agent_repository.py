from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.repositories import AgentRepository, AgentToolRegistryRepository, MemoryRepository, ProjectRepository
from app.schemas.agent import AgentChatRequest
from app.schemas.enums import MemoryType, TaskType
from app.schemas.memory import MemoryCreate
from app.schemas.project import ProjectCreate


def test_agent_repository_records_report_and_memory_tool_calls(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'agent.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="agent-demo", task_type=TaskType.detection, labels=["scratch", "OK"])
        )
        MemoryRepository(session).create(
            MemoryCreate(
                project_id=project.project_id,
                memory_type=MemoryType.case_memory,
                content="scratch edge texture should be reviewed by expert",
                defect_type="scratch",
                expert_verified=True,
            )
        )

        agent_repo = AgentRepository(session)
        report_run = agent_repo.chat(AgentChatRequest(project_id=project.project_id, message="请生成质量报告"))
        memory_run = agent_repo.chat(AgentChatRequest(project_id=project.project_id, message="搜索 scratch 相关记忆"))

        assert report_run.parsed_intent == "create_report"
        assert report_run.tool_calls[0].tool_name == "generate_report"
        assert report_run.final_result["report_job_id"]

        assert memory_run.parsed_intent == "search_memory"
        assert memory_run.tool_calls[0].tool_name == "search_memory"
        assert memory_run.final_result["hits"]

        loaded = agent_repo.get(report_run.agent_run_id)
        assert loaded.tool_calls[0].tool_name == "generate_report"

        trace = agent_repo.trace(report_run.agent_run_id)
        assert trace.agent_run_id == report_run.agent_run_id
        assert trace.tool_count == 1
        assert trace.tools[0].tool_name == "generate_report"


def test_agent_tool_registry_exposes_standard_tools() -> None:
    registry = AgentToolRegistryRepository()

    tools = registry.list()
    names = {tool.name for tool in tools}

    assert "dataset.validate" in names
    assert "training.generate_small_model_plan" in names
    assert "model.download_foundation_model" in names
    assert "report.generate" in names

    download_tool = registry.get("model.download_foundation_model")
    assert download_tool.requires_human_confirmation is True
    assert download_tool.starts_long_running_task is True
    assert download_tool.risk_level == "medium"
