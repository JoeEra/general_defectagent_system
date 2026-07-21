from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import (
    AgentRepository,
    AgentSettingRepository,
    AgentTaskRepository,
    AgentToolRegistryRepository,
    LLMProviderConfigRepository,
    OrchestrationRepository,
)
from app.db.session import get_db
from app.schemas.agent import (
    AgentChatRequest,
    AgentManagementExportItem,
    AgentRun,
    AgentRuntimeStatus,
    AgentSetting,
    AgentSettingUpdate,
    AgentTask,
    AgentTaskRequest,
    AgentToolSpec,
    ApprovalDecisionRequest,
    OrchestrationRun,
    OrchestrationRunRequest,
    OrchestratorDefinition,
    AgentTraceSummary,
    LLMProviderConfig,
    LLMProviderConfigCreate,
    LLMProviderConfigUpdate,
    LLMProviderTestRequest,
    LLMProviderTestResult,
)

router = APIRouter()


@router.get("/orchestrators", response_model=list[OrchestratorDefinition])
def list_orchestrators(db: Session = Depends(get_db)) -> list[OrchestratorDefinition]:
    return OrchestrationRepository(db).list_definitions()


@router.get("/orchestrators/{orchestrator_key}", response_model=OrchestratorDefinition)
def get_orchestrator(orchestrator_key: str, db: Session = Depends(get_db)) -> OrchestratorDefinition:
    return OrchestrationRepository(db).get_definition(orchestrator_key)


@router.post("/orchestrations", response_model=OrchestrationRun)
def start_orchestration(request: OrchestrationRunRequest, db: Session = Depends(get_db)) -> OrchestrationRun:
    return OrchestrationRepository(db).start(request)


@router.get("/orchestrations", response_model=list[OrchestrationRun])
def list_orchestrations(project_id: str | None = None, db: Session = Depends(get_db)) -> list[OrchestrationRun]:
    return OrchestrationRepository(db).list(project_id)


@router.get("/orchestrations/{orchestration_run_id}", response_model=OrchestrationRun)
def get_orchestration(orchestration_run_id: str, db: Session = Depends(get_db)) -> OrchestrationRun:
    return OrchestrationRepository(db).get(orchestration_run_id)


@router.post("/orchestrations/approvals/{approval_request_id}", response_model=OrchestrationRun)
def decide_orchestration_approval(
    approval_request_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> OrchestrationRun:
    return OrchestrationRepository(db).decide_approval(approval_request_id, request)


@router.post("/chat", response_model=AgentRun)
def chat(request: AgentChatRequest, db: Session = Depends(get_db)) -> AgentRun:
    return AgentRepository(db).chat(request)


@router.get("/llm-configs", response_model=list[LLMProviderConfig])
def list_llm_configs(db: Session = Depends(get_db)) -> list[LLMProviderConfig]:
    return LLMProviderConfigRepository(db).list()


@router.post("/llm-configs", response_model=LLMProviderConfig)
def create_llm_config(request: LLMProviderConfigCreate, db: Session = Depends(get_db)) -> LLMProviderConfig:
    return LLMProviderConfigRepository(db).create(request)


@router.put("/llm-configs/{config_id}", response_model=LLMProviderConfig)
def update_llm_config(
    config_id: str,
    request: LLMProviderConfigUpdate,
    db: Session = Depends(get_db),
) -> LLMProviderConfig:
    return LLMProviderConfigRepository(db).update(config_id, request)


@router.delete("/llm-configs/{config_id}")
def delete_llm_config(config_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return LLMProviderConfigRepository(db).delete(config_id)


@router.post("/llm-configs/{config_id}/test", response_model=LLMProviderTestResult)
def test_llm_config(
    config_id: str,
    request: LLMProviderTestRequest,
    db: Session = Depends(get_db),
) -> LLMProviderTestResult:
    return LLMProviderConfigRepository(db).test(config_id, request.prompt)


@router.get("/settings", response_model=list[AgentSetting])
def list_agent_settings(db: Session = Depends(get_db)) -> list[AgentSetting]:
    return AgentSettingRepository(db).list()


@router.get("/settings/status", response_model=list[AgentRuntimeStatus])
def list_agent_statuses(db: Session = Depends(get_db)) -> list[AgentRuntimeStatus]:
    return AgentSettingRepository(db).list_statuses()


@router.get("/management-export", response_model=list[AgentManagementExportItem])
def export_agent_management_info(db: Session = Depends(get_db)) -> list[AgentManagementExportItem]:
    return AgentSettingRepository(db).management_export()


@router.get("/settings/{agent_key}/status", response_model=AgentRuntimeStatus)
def get_agent_status(agent_key: str, db: Session = Depends(get_db)) -> AgentRuntimeStatus:
    return AgentSettingRepository(db).status(agent_key)


@router.get("/tools", response_model=list[AgentToolSpec])
def list_agent_tools(category: str | None = None) -> list[AgentToolSpec]:
    return AgentToolRegistryRepository().list(category)


@router.get("/tools/{tool_name}", response_model=AgentToolSpec)
def get_agent_tool(tool_name: str) -> AgentToolSpec:
    return AgentToolRegistryRepository().get(tool_name)


@router.put("/settings/{agent_key}", response_model=AgentSetting)
def update_agent_setting(
    agent_key: str,
    request: AgentSettingUpdate,
    db: Session = Depends(get_db),
) -> AgentSetting:
    return AgentSettingRepository(db).upsert(agent_key, request)


@router.post("/tasks", response_model=AgentTask)
def execute_agent_task(request: AgentTaskRequest, db: Session = Depends(get_db)) -> AgentTask:
    return AgentTaskRepository(db).execute(request)


@router.get("/tasks", response_model=list[AgentTask])
def list_agent_tasks(project_id: str | None = None, db: Session = Depends(get_db)) -> list[AgentTask]:
    return AgentTaskRepository(db).list(project_id)


@router.get("/tasks/{task_id}", response_model=AgentTask)
def get_agent_task(task_id: str, db: Session = Depends(get_db)) -> AgentTask:
    return AgentTaskRepository(db).get(task_id)


@router.get("/runs", response_model=list[AgentRun])
def list_agent_runs(project_id: str | None = None, db: Session = Depends(get_db)) -> list[AgentRun]:
    return AgentRepository(db).list(project_id)


@router.get("/runs/{agent_run_id}", response_model=AgentRun)
def get_agent_run(agent_run_id: str, db: Session = Depends(get_db)) -> AgentRun:
    return AgentRepository(db).get(agent_run_id)


@router.get("/runs/{agent_run_id}/trace", response_model=AgentTraceSummary)
def get_agent_run_trace(agent_run_id: str, db: Session = Depends(get_db)) -> AgentTraceSummary:
    return AgentRepository(db).trace(agent_run_id)
