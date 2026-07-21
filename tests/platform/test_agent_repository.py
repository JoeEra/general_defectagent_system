from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.repositories import (
    AgentRepository,
    AgentSettingRepository,
    AgentToolRegistryRepository,
    MemoryRepository,
    OrchestrationRepository,
    ProjectRepository,
)
from app.schemas.agent import AgentChatRequest, AgentSettingUpdate, ApprovalDecisionRequest, OrchestrationRunRequest
from app.schemas.enums import MemoryType, TaskType
from app.schemas.memory import MemoryCreate
from app.schemas.project import ProjectCreate


def test_agent_repository_records_report_and_memory_tool_calls(tmp_path) -> None:
    settings.data_dir = tmp_path / "runtime"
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
        report_run = agent_repo.chat(
            AgentChatRequest(project_id=project.project_id, message="请生成质量报告", allow_rule_fallback=True)
        )
        memory_run = agent_repo.chat(
            AgentChatRequest(project_id=project.project_id, message="搜索 scratch 相关记忆", allow_rule_fallback=True)
        )

        assert report_run.parsed_intent == "create_report"
        assert {call.tool_name for call in report_run.tool_calls} >= {"agent_preflight", "generate_report"}
        assert report_run.final_result["report_job_id"]

        assert memory_run.parsed_intent == "search_memory"
        assert {call.tool_name for call in memory_run.tool_calls} >= {"agent_preflight", "search_memory"}
        assert memory_run.final_result["hits"]

        loaded = agent_repo.get(report_run.agent_run_id)
        assert {call.tool_name for call in loaded.tool_calls} >= {"agent_preflight", "generate_report"}

        trace = agent_repo.trace(report_run.agent_run_id)
        assert trace.agent_run_id == report_run.agent_run_id
        assert trace.tool_count == 2
        assert {tool.tool_name for tool in trace.tools} >= {"agent_preflight", "generate_report"}

        runs = agent_repo.list(project.project_id)
        assert [run.agent_run_id for run in runs] == [memory_run.agent_run_id, report_run.agent_run_id]
        assert all(run.project_id == project.project_id for run in runs)
        assert all(run.tool_calls for run in runs)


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
    assert download_tool.risk_level == "high"


def test_agent_management_export_uses_sample_contract_and_masks_secrets(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'agent_export.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        repo = AgentSettingRepository(session)

        rows = repo.management_export()

        assert len(rows) >= 14
        assert {row.agent_key for row in rows} >= {
            "training_plan_agent",
            "small_model_training_agent",
            "dataset_config_agent",
            "big_model_plan_agent",
            "model_pull_agent",
            "model_finetune_agent",
            "vision_expert_agent",
            "report_agent",
            "review_reflection_agent",
            "experience_management_agent",
        }
        assert all(row.agent_version == "1.0.0" for row in rows)
        assert all(row.agent_type == "llm_agent" for row in rows)
        assert all(row.auth_type == "Bearer" for row in rows)
        assert all(row.api_key_token == "${AGENT_PLATFORM_TOKEN}" for row in rows)
        assert all(row.api_secret == "" for row in rows)
        assert all("sk-" not in str(row.model_dump()).lower() for row in rows)

        repo.upsert("training_plan_agent", AgentSettingUpdate(enabled=False))
        disabled = {row.agent_key: row for row in repo.management_export()}["training_plan_agent"]

        assert disabled.suggested_initial_status == "disabled"

        repo.upsert("vision_expert_agent", AgentSettingUpdate(runtime_type="local_fastapi", enabled=True))
        not_configured = {row.agent_key: row for row in repo.management_export()}["vision_expert_agent"]

        assert not_configured.suggested_initial_status == "not_configured"


def test_orchestration_runs_bind_agents_tools_and_pause_for_approval(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'orchestration.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="orchestration-demo", task_type=TaskType.detection, labels=["scratch", "OK"])
        )
        repository = OrchestrationRepository(session)

        definitions = {item.orchestrator_key: item for item in repository.list_definitions()}
        assert set(definitions) == {"training_orchestrator", "inspection_report_orchestrator"}
        assert any(binding.tool_name == "training.start_small_model_run" for member in definitions["training_orchestrator"].members for binding in member.tool_bindings)

        run = repository.start(
            OrchestrationRunRequest(project_id=project.project_id, orchestrator_key="training_orchestrator", user_requirement="训练 scratch 检测模型")
        )
        assert run.status == "waiting_approval"
        assert any(step.status == "succeeded" for step in run.steps)
        approval = next(item for item in run.approvals if item.status == "pending")
        assert approval.tool_name == "training.start_small_model_run"

        run = repository.decide_approval(approval.approval_request_id, ApprovalDecisionRequest(approved=True, decision_note="允许 dry-run"))
        assert run.status == "waiting_approval"
        assert any(item.tool_name == "model.download_foundation_model" and item.status == "pending" for item in run.approvals)

        while run.status == "waiting_approval":
            pending = next(item for item in run.approvals if item.status == "pending")
            run = repository.decide_approval(pending.approval_request_id, ApprovalDecisionRequest(approved=True))
        assert run.status == "succeeded"
        assert all(step.status == "succeeded" for step in run.steps)
