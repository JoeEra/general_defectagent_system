from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now


class LLMProviderConfigCreate(BaseModel):
    name: str
    provider: str = "deepseek"
    model_name: str = "deepseek-chat"
    base_url: str | None = None
    api_key: str = ""
    enabled: bool = True
    is_default: bool = False
    monthly_budget_cny: float = 0.0
    notes: str = ""


class LLMProviderConfigUpdate(BaseModel):
    name: str | None = None
    provider: str | None = None
    model_name: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    is_default: bool | None = None
    monthly_budget_cny: float | None = None
    notes: str | None = None


class LLMProviderConfig(BaseModel):
    config_id: str
    name: str
    provider: str
    model_name: str
    base_url: str | None = None
    masked_api_key: str
    key_status: str = "ready"
    enabled: bool
    is_default: bool
    monthly_budget_cny: float = 0.0
    used_budget_cny: float = 0.0
    remaining_budget_cny: float = 0.0
    quota_percent: float = 0.0
    notes: str = ""
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class LLMProviderTestRequest(BaseModel):
    prompt: str = "请用一句话确认模型 API 可用。"


class LLMProviderTestResult(BaseModel):
    ok: bool
    reply: str
    estimated_cost_cny: float = 0.0
    error: str | None = None


class AgentSmokeTestRequest(BaseModel):
    """Safe by default; external model calls require an explicit opt-in."""

    verify_external_llm: bool = False


class AgentSmokeTestItem(BaseModel):
    item_id: str
    scope: str
    title: str
    status: str
    summary: str
    runtime_source: str = ""
    details: list[str] = Field(default_factory=list)
    duration_ms: int = 0


class AgentSmokeTestResult(BaseModel):
    mode: str = "safe"
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime = Field(default_factory=utc_now)
    items: list[AgentSmokeTestItem] = Field(default_factory=list)
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class AgentSettingUpdate(BaseModel):
    provider_config_id: str | None = None
    runtime_type: str = "api"
    local_service_type: str = ""
    local_base_url: str = ""
    local_model_name: str = ""
    local_model_path: str = ""
    system_prompt: str | None = None
    enabled: bool = True
    notes: str = ""


class AgentSetting(BaseModel):
    agent_key: str
    display_name: str
    description: str
    provider_config_id: str | None = None
    provider_name: str | None = None
    runtime_type: str = "api"
    local_service_type: str = ""
    local_base_url: str = ""
    local_model_name: str = ""
    local_model_path: str = ""
    system_prompt: str
    enabled: bool = True
    notes: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AgentRuntimeStatus(BaseModel):
    agent_key: str
    display_name: str
    enabled: bool
    status: str
    runtime_type: str = "api"
    message: str
    provider_config_id: str | None = None
    provider_name: str | None = None
    local_service_type: str = ""
    local_base_url: str = ""
    local_model_name: str = ""
    local_model_path: str = ""


class AgentChatRequest(BaseModel):
    project_id: str | None = None
    message: str
    context: dict[str, Any] = Field(default_factory=dict)
    allow_rule_fallback: bool = False


class ToolCallLog(BaseModel):
    tool_call_id: str
    agent_run_id: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class AgentToolSpec(BaseModel):
    name: str
    display_name: str
    description: str
    category: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    requires_project: bool = True
    requires_human_confirmation: bool = False
    starts_long_running_task: bool = False
    risk_level: str = "low"
    endpoint: str = ""
    mcp_ready: bool = False


class AgentToolBinding(BaseModel):
    agent_key: str
    tool_name: str
    risk_level: str = "low"
    requires_human_confirmation: bool = False


class OrchestratorMember(BaseModel):
    agent_key: str
    display_name: str
    description: str
    sequence: int
    tool_bindings: list[AgentToolBinding] = Field(default_factory=list)


class OrchestratorDefinition(BaseModel):
    orchestrator_key: str
    display_name: str
    description: str
    purpose: str
    members: list[OrchestratorMember] = Field(default_factory=list)


class OrchestrationStep(BaseModel):
    step_id: str
    agent_key: str
    display_name: str
    sequence: int
    status: str
    tool_names: list[str] = Field(default_factory=list)
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ApprovalRequest(BaseModel):
    approval_request_id: str
    orchestration_run_id: str
    step_id: str
    tool_name: str
    risk_level: str
    status: str
    payload: dict[str, Any] = Field(default_factory=dict)
    decision_note: str = ""
    requested_at: datetime = Field(default_factory=utc_now)
    decided_at: datetime | None = None


class OrchestrationRunRequest(BaseModel):
    project_id: str | None = None
    orchestrator_key: str
    title: str = ""
    user_requirement: str = ""
    context: dict[str, Any] = Field(default_factory=dict)


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    decision_note: str = ""


class OrchestrationRun(BaseModel):
    orchestration_run_id: str
    project_id: str | None = None
    orchestrator_key: str
    title: str
    user_requirement: str = ""
    status: str
    context: dict[str, Any] = Field(default_factory=dict)
    steps: list[OrchestrationStep] = Field(default_factory=list)
    approvals: list[ApprovalRequest] = Field(default_factory=list)
    final_result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None


class AgentTraceSummary(BaseModel):
    agent_run_id: str
    project_id: str | None = None
    user_request: str
    parsed_intent: str
    status: str
    plan: list[str] = Field(default_factory=list)
    tool_count: int = 0
    tools: list[ToolCallLog] = Field(default_factory=list)
    final_result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None


class AgentManagementExportItem(BaseModel):
    agent_key: str
    agent_name: str
    agent_version: str = "1.0.0"
    agent_type: str = "llm_agent"
    description: str
    model_binding_required: bool = False
    prompt_managed_externally: bool = False
    default_parameters: dict[str, Any] = Field(default_factory=dict)
    code_path: str = "backend/app/db/repositories.py::AGENT_SETTING_DEFAULTS"
    api_endpoint: str
    auth_type: str = "Bearer"
    api_key_token: str = "${AGENT_PLATFORM_TOKEN}"
    api_secret: str = ""
    flow_id: str = ""
    suggested_initial_status: str = "running"


class AgentRun(BaseModel):
    agent_run_id: str
    project_id: str | None = None
    user_request: str
    parsed_intent: str
    plan: list[str] = Field(default_factory=list)
    tool_calls: list[ToolCallLog] = Field(default_factory=list)
    final_result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None


class AgentTaskRequest(BaseModel):
    project_id: str | None = None
    task_type: str = "task_report"
    title: str = ""
    user_requirement: str = ""
    context: dict[str, Any] = Field(default_factory=dict)
    provider_config_id: str | None = None
    allow_rule_fallback: bool = False


class AgentTask(BaseModel):
    task_id: str
    project_id: str | None = None
    task_type: str
    title: str
    status: str = "pending"
    steps: list[str] = Field(default_factory=list)
    result: dict[str, Any] = Field(default_factory=dict)
    provider_config_id: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
