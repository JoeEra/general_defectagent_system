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
    AgentSmokeTestItem,
    AgentSmokeTestRequest,
    AgentSmokeTestResult,
    AgentTask,
    AgentTaskRequest,
    AgentToolSpec,
    AgentTraceSummary,
    ApprovalDecisionRequest,
    LLMProviderConfig,
    LLMProviderConfigCreate,
    LLMProviderConfigUpdate,
    LLMProviderTestRequest,
    LLMProviderTestResult,
    OrchestrationRun,
    OrchestrationRunRequest,
    OrchestratorDefinition,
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


@router.post("/smoke-tests", response_model=AgentSmokeTestResult)
def run_agent_smoke_tests(request: AgentSmokeTestRequest, db: Session = Depends(get_db)) -> AgentSmokeTestResult:
    """Check configuration and dry-run wiring without starting business tasks.

    A real provider request is deliberately opt-in because it can consume quota.
    """
    import time

    settings = AgentSettingRepository(db)
    registry = AgentToolRegistryRepository()
    orchestrations = OrchestrationRepository(db)
    items: list[AgentSmokeTestItem] = [
        AgentSmokeTestItem(
            item_id="platform-readiness",
            scope="platform",
            title="平台与配置存储",
            status="passed",
            summary="后端已读取智能体配置、模型 API 配置和工具注册表。",
            details=["本测试不会创建训练、数据集或推理任务。"],
        )
    ]
    statuses = settings.list_statuses()
    known_tools = {tool.name for tool in registry.list()}
    bound_tools: dict[str, list[str]] = {status.agent_key: [] for status in statuses}
    definitions = orchestrations.list_definitions()
    for definition in definitions:
        for member in definition.members:
            bound_tools.setdefault(member.agent_key, []).extend(binding.tool_name for binding in member.tool_bindings)

    for status in statuses:
        item_started = time.perf_counter()
        tool_names = sorted(set(bound_tools.get(status.agent_key, [])))
        missing_tools = [name for name in tool_names if name not in known_tools]
        if status.status in {"ready", "default_ready"} and not missing_tools:
            outcome = "passed"
            summary = "运行来源与授权工具均已就绪，可进入 dry-run 编排。"
        elif status.status == "fallback":
            outcome = "warning"
            summary = "未配置可用模型 API；当前只能按本地规则回退。"
        elif status.status == "disabled":
            outcome = "warning"
            summary = "智能体已停用，未纳入可执行链路。"
        else:
            outcome = "failed"
            summary = status.message
        if missing_tools:
            outcome = "failed"
            summary = f"存在未注册工具：{'、'.join(missing_tools)}。"
        items.append(
            AgentSmokeTestItem(
                item_id=f"agent:{status.agent_key}",
                scope="agent",
                title=status.display_name,
                status=outcome,
                summary=summary,
                runtime_source=status.provider_name or status.runtime_type,
                details=[status.message, f"授权工具：{'、'.join(tool_names) or '无'}"],
                duration_ms=round((time.perf_counter() - item_started) * 1000),
            )
        )

    for definition in definitions:
        missing = [binding.tool_name for member in definition.members for binding in member.tool_bindings if binding.tool_name not in known_tools]
        items.append(
            AgentSmokeTestItem(
                item_id=f"orchestrator:{definition.orchestrator_key}",
                scope="orchestration",
                title=f"{definition.display_name} dry-run",
                status="failed" if missing else "passed",
                summary=(f"编排包含 {len(definition.members)} 个节点；高风险步骤仍会停在审批边界。" if not missing else f"编排引用未注册工具：{'、'.join(sorted(set(missing)))}。"),
                details=[f"节点：{'、'.join(member.display_name for member in definition.members)}"],
            )
        )

    if request.verify_external_llm:
        checked: set[str] = set()
        providers = LLMProviderConfigRepository(db)
        for status in statuses:
            config_id = status.provider_config_id
            if not config_id or config_id in checked or status.status not in {"ready", "default_ready"}:
                continue
            checked.add(config_id)
            item_started = time.perf_counter()
            result = providers.test(config_id, "请仅回复：连接正常")
            items.append(
                AgentSmokeTestItem(
                    item_id=f"provider:{config_id}",
                    scope="external_model",
                    title=f"外部模型连通性：{status.provider_name or config_id}",
                    status="passed" if result.ok else "failed",
                    summary="已完成真实模型连通性请求。" if result.ok else (result.error or "模型未返回有效响应。"),
                    runtime_source=status.provider_name or config_id,
                    details=[f"估算费用：{result.estimated_cost_cny:.4f} 元", result.reply[:240] if result.ok else ""],
                    duration_ms=round((time.perf_counter() - item_started) * 1000),
                )
            )

    return AgentSmokeTestResult(
        mode="external-model" if request.verify_external_llm else "safe",
        items=items,
        passed=sum(item.status == "passed" for item in items),
        warnings=sum(item.status == "warning" for item in items),
        failed=sum(item.status == "failed" for item in items),
    )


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
