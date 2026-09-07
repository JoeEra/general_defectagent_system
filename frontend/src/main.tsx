import {
  App as AntApp,
  Badge,
  Button,
  Checkbox,
  Descriptions,
  Drawer,
  Empty,
  Form,
  Input,
  InputNumber,
  Layout,
  List,
  Modal,
  Progress,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
  message
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import {
  Bot,
  Brain,
  ClipboardCheck,
  Database,
  FileText,
  FlaskConical,
  FolderPlus,
  Gauge,
  Layers,
  MessageSquareText,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Key, ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { apiDelete, apiGet, apiPost, apiPostFormWithProgress, apiPut } from './api/client'
import './styles.css'

const FILE_UPLOAD_TIMEOUT_MS = Math.max(10_000, Number(import.meta.env.VITE_UPLOAD_FILE_TIMEOUT_MS) || 120_000)

type LabelMapping = {
  name: string
  code: string
}

type LabelRow = LabelMapping & {
  key: string
}

type Project = {
  project_id: string
  name: string
  task_type: string
  industry: string
  object_type: string
  labels: string[]
  description: string
}

type DatasetVersion = {
  dataset_version_id: string
  project_id: string
  name: string
  source_uri: string
  task_type: string
  labels: string[]
  label_mode: string
  label_map: LabelMapping[]
  status: string
}

type DatasetProfile = {
  dataset_version_id: string
  task_type: string
  dataset_size: number
  num_classes: number
  class_distribution: Record<string, number>
  metadata: {
    label_mode?: string
    label_map?: LabelMapping[]
  }
}

type DatasetUploadResponse = {
  source_uri: string
  file_count: number
  total_bytes: number
}

type DatasetIntakeOption = {
  option_id: string
  title: string
  summary: string
  task_type: string
  label_mode: 'directory_name' | 'label_code'
  confidence: number
  recommended: boolean
  labels: string[]
  label_map: LabelMapping[]
  reasons: string[]
}

type DatasetIntakeAnalysis = {
  source_uri: string
  file_count: number
  total_bytes: number
  status: string
  source: string
  detected_structure: string
  evidence: string[]
  warnings: string[]
  options: DatasetIntakeOption[]
}

type DatasetUploadStatus = 'idle' | 'uploading' | 'paused' | 'checking' | 'analyzing' | 'awaiting_confirmation' | 'done'

type DatasetValidationReport = {
  dataset_version_id: string
  detected_format: string
  total_images: number
  class_distribution: Record<string, number>
  duplicate_count: number
  corrupt_count: number
  warnings: string[]
  manifest_uri?: string
}

type DatasetConfigPlan = {
  dataset_version_id: string
  project_id: string
  status?: string
  confidence?: number
  decision_summary?: string
  evidence?: string[]
  analysis_steps?: {
    stage: string
    title: string
    status: string
    observation: string
    conclusion: string
  }[]
  split_strategy: Record<string, unknown>
  tier_strategy: Record<string, unknown>
  augmentation_strategy: Record<string, unknown>
  generation_model_placeholder: Record<string, unknown>
  warnings: string[]
  source: string
}

type DatasetProcessResult = {
  dataset_version_id: string
  output_dir: string
  train_count: number
  val_count: number
  holdout_count: number
  head_count: number
  middle_count: number
  tail_count: number
  manifest_uri: string
  logs: string[]
}

type DatasetAugmentResult = {
  dataset_version_id: string
  output_dir: string
  generated_count: number
  manifest_uri: string
  logs: string[]
}

type DatasetGenerationPlaceholder = {
  dataset_version_id: string
  status: string
  message: string
  suggested_inputs: string[]
}

type TrainingPlan = {
  training_plan_id: string
  project_id: string
  dataset_version_id: string
  task_type: string
  recommended_models: { name: string; reason: string }[]
  fallback_models: string[]
  preprocessing: string[]
  augmentations: string[]
  hyperparameters: Record<string, unknown>
  environment_setup: string[]
  training_commands: string[]
  validation_commands: string[]
  evaluation_metrics: string[]
  export_formats: string[]
  threshold_recommendations: Record<string, number>
  risk_notes: string[]
  source: string
  created_at: string
}

type TrainingRun = {
  training_run_id: string
  project_id: string
  dataset_version_id: string
  training_plan_id: string
  status: string
  progress: number
  logs: string[]
  metrics: Record<string, number>
  artifact_uri?: string
  model_version_id?: string
  error_message?: string
}

type BigModelFineTunePlan = {
  recommended_model: string
  backup_models: string[]
  method: string
  quantization: string
  estimated_vram_gb: number
  download_commands: string[]
  fine_tune_commands: string[]
  evaluation_metrics: string[]
  notes: string[]
  source?: string
}

type GeneratedPlan = {
  plan_id: string
  project_id: string
  plan_type: string
  title: string
  status: string
  summary: string
  source: string
  payload: Record<string, unknown>
  created_at: string
  updated_at: string
}

type EnvironmentCheckResult = {
  ok: boolean
  status: string
  checks: { name: string; ok: boolean; message: string }[]
  suggestions: string[]
}

type ModelAssetTask = {
  task_id: string
  project_id: string
  task_type: string
  status: string
  progress: number
  command: string
  target_dir: string
  process_id?: number
  logs: string[]
  error_message?: string
}

type BigModelFineTunePackage = {
  project_id: string
  package_dir: string
  dataset_path: string
  readme_path: string
  command_path?: string
  sample_count: number
  local_model_dir?: string
  notes: string[]
}

type ModelVersion = {
  model_version_id: string
  project_id: string
  name: string
  version: string
  task_type: string
  framework: string
  stage: string
  artifact_uri: string
  metrics: Record<string, number>
}

type InferenceJob = {
  inference_job_id: string
  project_id: string
  model_version_id: string
  status: string
  total: number
  succeeded: number
  failed: number
}

type InferenceUploadResponse = {
  image_paths: string[]
  file_count: number
  total_bytes: number
  source_uri: string
}

type InferenceResult = {
  inference_result_id: string
  inference_job_id: string
  image_id: string
  image_uri: string
  decision: string
  defects: Record<string, unknown>[]
  small_model_confidence: number
  risk_score: number
  routing_decision: string
  final_decision?: string
}

type ReviewTask = {
  review_task_id: string
  project_id: string
  inference_result_id: string
  reason: string
  priority: number
  status: string
}

type MemoryItem = {
  memory_id: string
  project_id: string
  memory_type: string
  content: string
  defect_type?: string
  expert_verified: boolean
  tags: string[]
}

type MemoryHit = {
  item: MemoryItem
  relevance_score: number
}

type ReportJob = {
  report_job_id: string
  project_id: string
  status: string
  report_type: string
  summary: Record<string, unknown>
  narrative: string
  artifact_uri?: string
}

type AgentRun = {
  agent_run_id: string
  parsed_intent: string
  plan: string[]
  final_result: Record<string, unknown>
  tool_calls: { tool_name: string; result: Record<string, unknown> }[]
}

type LLMConfig = {
  config_id: string
  name: string
  provider: string
  model_name: string
  base_url?: string
  masked_api_key: string
  key_status: 'ready' | 'needs_key_reentry' | 'missing'
  enabled: boolean
  is_default: boolean
  monthly_budget_cny: number
  used_budget_cny: number
  remaining_budget_cny: number
  quota_percent: number
  notes: string
}

type AgentSetting = {
  agent_key: string
  display_name: string
  description: string
  provider_config_id?: string
  provider_name?: string
  runtime_type: string
  local_service_type: string
  local_base_url: string
  local_model_name: string
  local_model_path: string
  system_prompt: string
  enabled: boolean
  notes: string
}

type AgentRuntimeStatus = {
  agent_key: string
  display_name: string
  enabled: boolean
  status: string
  runtime_type: string
  message: string
  provider_config_id?: string
  provider_name?: string
  local_service_type: string
  local_base_url: string
  local_model_name: string
  local_model_path: string
}

type AgentSmokeTestItem = {
  item_id: string
  scope: 'platform' | 'agent' | 'orchestration' | 'external_model'
  title: string
  status: 'passed' | 'warning' | 'failed'
  summary: string
  runtime_source: string
  details: string[]
  duration_ms: number
}

type AgentSmokeTestResult = {
  mode: 'safe' | 'external-model'
  items: AgentSmokeTestItem[]
  passed: number
  warnings: number
  failed: number
}

type AgentTask = {
  task_id: string
  project_id?: string
  task_type: string
  title: string
  status: string
  steps: string[]
  result: Record<string, unknown>
  provider_config_id?: string
  error?: string
}

type AgentToolSpec = {
  name: string
  display_name: string
  description: string
  category: string
  input_schema: Record<string, unknown>
  output_schema: Record<string, unknown>
  requires_project: boolean
  requires_human_confirmation: boolean
  starts_long_running_task: boolean
  risk_level: string
  endpoint: string
  mcp_ready: boolean
}

type AgentToolBinding = {
  agent_key: string
  tool_name: string
  risk_level: string
  requires_human_confirmation: boolean
}

type OrchestratorDefinition = {
  orchestrator_key: string
  display_name: string
  description: string
  purpose: string
  members: {
    agent_key: string
    display_name: string
    description: string
    sequence: number
    tool_bindings: AgentToolBinding[]
  }[]
}

type OrchestrationRun = {
  orchestration_run_id: string
  project_id?: string
  orchestrator_key: string
  title: string
  user_requirement: string
  status: string
  steps: {
    step_id: string
    agent_key: string
    display_name: string
    sequence: number
    status: string
    tool_names: string[]
    result: Record<string, unknown>
    error?: string
  }[]
  approvals: {
    approval_request_id: string
    tool_name: string
    risk_level: string
    status: string
    decision_note: string
  }[]
  final_result: Record<string, unknown>
  error?: string
}

type ActionKey =
  | 'dataset'
  | 'labelMapping'
  | 'trainingPlan'
  | 'bigModelPlan'
  | 'importModel'
  | 'inference'
  | 'review'
  | 'memory'
  | 'memorySearch'
  | 'report'
  | 'llmConfig'
  | 'agentSetting'
  | 'agentTask'
  | 'agent'

type DetailState = {
  title: string
  content: ReactNode
}

const taskTypes = [
  { label: '缺陷检测', value: 'detection' },
  { label: '缺陷分类', value: 'classification' },
  { label: '缺陷分割', value: 'segmentation' },
  { label: '异常检测', value: 'anomaly_detection' }
]

function taskTypeText(value: string) {
  return taskTypes.find((item) => item.value === value)?.label ?? value
}

const actionTitles: Record<ActionKey, string> = {
  dataset: '提交并检查数据集',
  labelMapping: '配置标签映射',
  trainingPlan: '生成训练方案',
  bigModelPlan: '大模型微调方案',
  importModel: '导入模型',
  inference: '批量推理',
  review: '提交复审结论',
  memory: '写入经验记忆',
  memorySearch: '搜索经验记忆',
  report: '生成质量报告',
  llmConfig: '配置模型 API',
  agentSetting: '配置智能体',
  agentTask: '编排智能体任务',
  agent: '质检智能体'
}

function nextKey(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID()
  return `label-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function createEmptyLabelRows(): LabelRow[] {
  return [{ key: nextKey(), name: '', code: '' }]
}

function toLines(value: string | undefined): string[] {
  return (value ?? '')
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

function formatJson(value: unknown): string {
  return JSON.stringify(value ?? {}, null, 2)
}

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  if (value < 1024 * 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MB`
  return `${(value / 1024 / 1024 / 1024).toFixed(1)} GB`
}

function shortId(value: string | undefined): string {
  if (!value) return '-'
  return value.length > 18 ? `${value.slice(0, 10)}...${value.slice(-6)}` : value
}

function formatDateTime(value: string | undefined): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

function tagColor(value: string): string {
  if (['succeeded', 'resolved', 'champion', 'OK', 'accept', 'validated'].includes(value)) return 'green'
  if (['NG', 'failed', 'create_alert', 'invalid'].includes(value)) return 'red'
  if (['cancelled'].includes(value)) return 'default'
  if (['UNCERTAIN', 'pending', 'queued', 'running', 'evaluating', 'registering', 'create_review_task', 'call_big_model', 'validating_dataset'].includes(value)) return 'orange'
  return 'blue'
}

function agentStatusColor(value: string): string {
  if (value === 'ready') return 'green'
  if (value === 'default_ready') return 'blue'
  if (value === 'fallback') return 'orange'
  if (value === 'not_configured') return 'red'
  if (value === 'disabled') return 'default'
  return 'blue'
}

function agentStatusText(value: string): string {
  if (value === 'ready') return '可运行'
  if (value === 'default_ready') return '默认接入'
  if (value === 'fallback') return '回退'
  if (value === 'not_configured') return '未配置'
  if (value === 'disabled') return '停用'
  return value
}

function smokeTestColor(value: AgentSmokeTestItem['status']): string {
  if (value === 'passed') return 'green'
  if (value === 'warning') return 'orange'
  return 'red'
}

function smokeTestText(value: AgentSmokeTestItem['status']): string {
  return { passed: '通过', warning: '需关注', failed: '失败' }[value]
}

function isTrainingActive(status: string): boolean {
  return ['queued', 'running', 'evaluating', 'registering'].includes(status)
}

function isTaskTerminal(status: string): boolean {
  return ['succeeded', 'failed', 'cancelled', 'partially_failed'].includes(status)
}

function metricPercent(metrics: Record<string, number> | undefined, keys: string[]): string {
  const value = keys.map((key) => metrics?.[key]).find((item) => typeof item === 'number')
  return typeof value === 'number' ? `${Math.round(value * 1000) / 10}%` : '-'
}

function trainingErrorText(error: string | undefined): string {
  if (!error) return ''
  const normalized = error.toLowerCase()
  if (normalized.includes('cublas_status_alloc_failed') || normalized.includes('cuda out of memory') || normalized.includes('out of memory')) {
    return '显卡资源不足或正在被其它训练任务占用。建议先停止其它 GPU 任务，或把训练设备改为 CPU，或降低 batch size / image size 后重新训练。'
  }
  if (normalized.includes('cuda error')) {
    return 'CUDA 训练环境异常。请检查显卡占用、驱动/CUDA 版本和当前训练参数。'
  }
  if (normalized.includes('real training') || normalized.includes('真实训练未启用')) {
    return '真实训练未启用。请在服务器设置 ENABLE_REAL_TRAINING=true 后重启后端。'
  }
  return error
}

function providerDefaults(provider: string) {
  if (provider === 'deepseek') return { model_name: 'deepseek-chat', base_url: 'https://api.deepseek.com' }
  if (provider === 'qwen') return { model_name: 'qwen-plus', base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1' }
  if (provider === 'openai' || provider === 'gpt') return { model_name: 'gpt-4o-mini', base_url: 'https://api.openai.com/v1' }
  return { model_name: '', base_url: '' }
}

function taskTypeLabel(value: string): string {
  return (
    {
      task_report: '任务报告',
      plan_schedule: '方案安排',
      vision_expert_review: '视觉专家评审',
      training_plan: '训练方案',
      big_model_plan: '大模型微调方案',
      dataset_config: '数据集配置方案'
    }[value] ?? value
  )
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre className="json-block">{formatJson(value)}</pre>
}

function PlanSourceStatus({ source }: { source?: string }) {
  const normalized = source?.trim()
  if (normalized === 'local-rule') {
    return (
      <Tooltip title="当前结果由系统固定规则生成，并非外部模型输出。">
        <Tag color="orange" className="plan-source-status">固定规则（非模型生成）</Tag>
      </Tooltip>
    )
  }
  if (!normalized || normalized === 'unknown' || normalized === 'system') {
    return <Tag className="plan-source-status">来源未记录</Tag>
  }
  return (
    <Tooltip title={`当前结果由 ${normalized} 生成。`}>
      <Tag color="blue" className="plan-source-status">模型生成 · {normalized}</Tag>
    </Tooltip>
  )
}

function DatasetReasoningTrace({ plan }: { plan: DatasetConfigPlan }) {
  const steps = plan.analysis_steps ?? []
  const evidence = plan.evidence ?? []
  if (!steps.length && !evidence.length && !plan.decision_summary) return null
  return (
    <section className="reasoning-panel" aria-label="配置方案分析过程">
      <div className="reasoning-head">
        <div>
          <span className="reasoning-eyebrow"><Brain size={15} aria-hidden="true" /> 可审计分析过程</span>
          <strong>{plan.decision_summary || '已完成数据集结构化分析'}</strong>
        </div>
        {typeof plan.confidence === 'number' && (
          <div className="reasoning-confidence" aria-label={`方案置信度 ${Math.round(plan.confidence * 100)}%`}>
            <span>置信度</span>
            <strong>{Math.round(plan.confidence * 100)}%</strong>
          </div>
        )}
      </div>
      {evidence.length > 0 && (
        <div className="reasoning-evidence">
          <span>主要依据</span>
          <div>{evidence.map((item) => <Tag key={item}>{item}</Tag>)}</div>
        </div>
      )}
      {steps.length > 0 && (
        <ol className="reasoning-steps">
          {steps.map((step, index) => (
            <li className={step.status === 'warning' ? 'warning' : ''} key={`${step.stage}-${index}`}>
              <span className="reasoning-step-index" aria-hidden="true">{index + 1}</span>
              <div>
                <div className="reasoning-step-title">
                  <strong>{step.title}</strong>
                  <Tag color={step.status === 'warning' ? 'orange' : 'green'}>{step.status === 'warning' ? '需关注' : '已完成'}</Tag>
                </div>
                <p><span>观察</span>{step.observation}</p>
                <p><span>结论</span>{step.conclusion}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
      <small className="reasoning-note">这里展示的是可验证的依据与决策摘要，不包含模型不可审计的内部隐藏推理。</small>
    </section>
  )
}

function ClassDistribution({ distribution }: { distribution: Record<string, number> }) {
  const rows = Object.entries(distribution).sort(([, left], [, right]) => right - left)
  const maxCount = Math.max(...rows.map(([, count]) => count), 1)
  if (!rows.length) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无类别分布" />
  return (
    <div className="distribution-grid">
      {rows.map(([label, count]) => (
        <div className="distribution-item" key={label}>
          <div className="distribution-item-head">
            <span>{label}</span>
            <strong>{count}</strong>
          </div>
          <div className="distribution-bar">
            <i style={{ width: `${Math.max(4, (count / maxCount) * 100)}%` }} />
          </div>
        </div>
      ))}
    </div>
  )
}

function DatasetConfigPlanDetail({ plan }: { plan: DatasetConfigPlan }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <DatasetReasoningTrace plan={plan} />
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="生成状态"><PlanSourceStatus source={plan.source} /></Descriptions.Item>
        <Descriptions.Item label="划分策略">
          <JsonBlock value={plan.split_strategy} />
        </Descriptions.Item>
        <Descriptions.Item label="头中尾分层">
          <JsonBlock value={plan.tier_strategy} />
        </Descriptions.Item>
        <Descriptions.Item label="增强策略">
          <JsonBlock value={plan.augmentation_strategy} />
        </Descriptions.Item>
        <Descriptions.Item label="生成模型预留">
          <JsonBlock value={plan.generation_model_placeholder} />
        </Descriptions.Item>
        <Descriptions.Item label="风险提示">{plan.warnings.join('；') || '无'}</Descriptions.Item>
      </Descriptions>
    </Space>
  )
}

function DatasetProcessDetail({ result }: { result: DatasetProcessResult }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <Descriptions bordered column={{ xs: 1, sm: 2 }} size="small">
        <Descriptions.Item label="输出目录">{result.output_dir}</Descriptions.Item>
        <Descriptions.Item label="Manifest">{result.manifest_uri}</Descriptions.Item>
        <Descriptions.Item label="训练集">{result.train_count}</Descriptions.Item>
        <Descriptions.Item label="验证集">{result.val_count}</Descriptions.Item>
        <Descriptions.Item label="保留集">{result.holdout_count}</Descriptions.Item>
        <Descriptions.Item label="头部数据">{result.head_count}</Descriptions.Item>
        <Descriptions.Item label="中部数据">{result.middle_count}</Descriptions.Item>
        <Descriptions.Item label="尾部数据">{result.tail_count}</Descriptions.Item>
      </Descriptions>
      <List size="small" header="处理日志" bordered dataSource={result.logs} renderItem={(item) => <List.Item>{item}</List.Item>} />
    </Space>
  )
}

function DatasetAugmentDetail({ result }: { result: DatasetAugmentResult }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="生成数量">{result.generated_count}</Descriptions.Item>
        <Descriptions.Item label="输出目录">{result.output_dir}</Descriptions.Item>
        <Descriptions.Item label="Manifest">{result.manifest_uri}</Descriptions.Item>
      </Descriptions>
      <List size="small" header="增强日志" bordered dataSource={result.logs} renderItem={(item) => <List.Item>{item}</List.Item>} />
    </Space>
  )
}

function DatasetGenerationPlaceholderDetail({ result }: { result: DatasetGenerationPlaceholder }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="状态">{result.status}</Descriptions.Item>
        <Descriptions.Item label="说明">{result.message}</Descriptions.Item>
      </Descriptions>
      <List size="small" header="后续接入需要的输入" bordered dataSource={result.suggested_inputs} renderItem={(item) => <List.Item>{item}</List.Item>} />
    </Space>
  )
}

function normalizeTrainingPlanPayload(payload: Record<string, unknown>): TrainingPlan {
  const plan = payload as Partial<TrainingPlan>
  return {
    training_plan_id: String(plan.training_plan_id ?? ''),
    project_id: String(plan.project_id ?? ''),
    dataset_version_id: String(plan.dataset_version_id ?? ''),
    task_type: String(plan.task_type ?? 'classification'),
    recommended_models: Array.isArray(plan.recommended_models) ? plan.recommended_models : [],
    fallback_models: Array.isArray(plan.fallback_models) ? plan.fallback_models : [],
    preprocessing: Array.isArray(plan.preprocessing) ? plan.preprocessing : [],
    augmentations: Array.isArray(plan.augmentations) ? plan.augmentations : [],
    hyperparameters: plan.hyperparameters ?? {},
    environment_setup: Array.isArray(plan.environment_setup) ? plan.environment_setup : [],
    training_commands: Array.isArray(plan.training_commands) ? plan.training_commands : [],
    validation_commands: Array.isArray(plan.validation_commands) ? plan.validation_commands : [],
    evaluation_metrics: Array.isArray(plan.evaluation_metrics) ? plan.evaluation_metrics : [],
    export_formats: Array.isArray(plan.export_formats) ? plan.export_formats : [],
    threshold_recommendations: plan.threshold_recommendations ?? {},
    risk_notes: Array.isArray(plan.risk_notes) ? plan.risk_notes : [],
    source: typeof plan.source === 'string' ? plan.source : 'unknown',
    created_at: String(plan.created_at ?? '')
  }
}

function normalizeBigModelPlanPayload(payload: Record<string, unknown>): BigModelFineTunePlan {
  const plan = payload as Partial<BigModelFineTunePlan>
  return {
    recommended_model: String(plan.recommended_model ?? ''),
    backup_models: Array.isArray(plan.backup_models) ? plan.backup_models : [],
    method: String(plan.method ?? ''),
    quantization: String(plan.quantization ?? ''),
    estimated_vram_gb: Number(plan.estimated_vram_gb ?? 0),
    download_commands: Array.isArray(plan.download_commands) ? plan.download_commands : [],
    fine_tune_commands: Array.isArray(plan.fine_tune_commands) ? plan.fine_tune_commands : [],
    evaluation_metrics: Array.isArray(plan.evaluation_metrics) ? plan.evaluation_metrics : [],
    notes: Array.isArray(plan.notes) ? plan.notes : [],
    source: typeof plan.source === 'string' ? plan.source : undefined
  }
}

function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [selectedProjectId, setSelectedProjectId] = useState<string>()
  const [activeTab, setActiveTab] = useState('orchestration')
  const [datasets, setDatasets] = useState<DatasetVersion[]>([])
  const [datasetReport, setDatasetReport] = useState<DatasetValidationReport>()
  const [datasetProfile, setDatasetProfile] = useState<DatasetProfile>()
  const [datasetConfigPlan, setDatasetConfigPlan] = useState<DatasetConfigPlan>()
  const [datasetProcessResult, setDatasetProcessResult] = useState<DatasetProcessResult>()
  const [datasetAugmentResult, setDatasetAugmentResult] = useState<DatasetAugmentResult>()
  const [trainingPlan, setTrainingPlan] = useState<TrainingPlan>()
  const [bigModelPlan, setBigModelPlan] = useState<BigModelFineTunePlan>()
  const [advancedFineTuneOpen, setAdvancedFineTuneOpen] = useState(false)
  const [planRecords, setPlanRecords] = useState<GeneratedPlan[]>([])
  const [trainingRuns, setTrainingRuns] = useState<TrainingRun[]>([])
  const [modelAssetTasks, setModelAssetTasks] = useState<ModelAssetTask[]>([])
  const [models, setModels] = useState<ModelVersion[]>([])
  const [inferenceJobs, setInferenceJobs] = useState<InferenceJob[]>([])
  const [inferenceResults, setInferenceResults] = useState<InferenceResult[]>([])
  const [inferenceFiles, setInferenceFiles] = useState<File[]>([])
  const [inferenceUploadProgress, setInferenceUploadProgress] = useState<number | null>(null)
  const [inferenceUploadStage, setInferenceUploadStage] = useState('')
  const [reviewTasks, setReviewTasks] = useState<ReviewTask[]>([])
  const [memories, setMemories] = useState<MemoryItem[]>([])
  const [reports, setReports] = useState<ReportJob[]>([])
  const [agentRun, setAgentRun] = useState<AgentRun>()
  const [llmConfigs, setLlmConfigs] = useState<LLMConfig[]>([])
  const [agentSettings, setAgentSettings] = useState<AgentSetting[]>([])
  const [agentStatuses, setAgentStatuses] = useState<AgentRuntimeStatus[]>([])
  const [agentSmokeTest, setAgentSmokeTest] = useState<AgentSmokeTestResult>()
  const [agentTools, setAgentTools] = useState<AgentToolSpec[]>([])
  const [orchestrators, setOrchestrators] = useState<OrchestratorDefinition[]>([])
  const [orchestrationRuns, setOrchestrationRuns] = useState<OrchestrationRun[]>([])
  const [selectedOrchestrationRun, setSelectedOrchestrationRun] = useState<OrchestrationRun>()
  const [activeOrchestratorKey, setActiveOrchestratorKey] = useState('training_orchestrator')
  const [selectedRowKeys, setSelectedRowKeys] = useState<Record<string, string[]>>({})
  const [busy, setBusy] = useState(false)
  const [action, setAction] = useState<ActionKey>()
  const [detail, setDetail] = useState<DetailState>()
  const [projectModalOpen, setProjectModalOpen] = useState(false)
  const [datasetFiles, setDatasetFiles] = useState<File[]>([])
  const [datasetUploadProgress, setDatasetUploadProgress] = useState<number | null>(null)
  const [datasetUploadStage, setDatasetUploadStage] = useState('')
  const [datasetUploadStatus, setDatasetUploadStatus] = useState<DatasetUploadStatus>('idle')
  const [uploadedFileCount, setUploadedFileCount] = useState(0)
  const [datasetUploadId, setDatasetUploadId] = useState<string>()
  const [datasetIntakeAnalysis, setDatasetIntakeAnalysis] = useState<DatasetIntakeAnalysis>()
  const [selectedDatasetIntakeOptionId, setSelectedDatasetIntakeOptionId] = useState<string>()
  const [pendingDatasetUpload, setPendingDatasetUpload] = useState<DatasetUploadResponse>()
  const [mappingDataset, setMappingDataset] = useState<DatasetVersion>()
  const [datasetPendingDeletion, setDatasetPendingDeletion] = useState<DatasetVersion>()
  const [agentSettingProvider, setAgentSettingProvider] = useState<LLMConfig>()
  const [agentRuntimeType, setAgentRuntimeType] = useState<'api' | 'local_fastapi' | 'local_model'>('api')
  const [editingLlmConfig, setEditingLlmConfig] = useState<LLMConfig>()
  const [labelRows, setLabelRows] = useState<LabelRow[]>(createEmptyLabelRows)
  const folderInputRef = useRef<HTMLInputElement>(null)
  const zipInputRef = useRef<HTMLInputElement>(null)
  const inferenceImageInputRef = useRef<HTMLInputElement>(null)
  const inferenceFolderInputRef = useRef<HTMLInputElement>(null)
  const uploadAbortRef = useRef<AbortController | null>(null)
  const datasetUploadIdRef = useRef<string | undefined>(undefined)
  const uploadCursorRef = useRef(0)
  const uploadStopModeRef = useRef<'pause' | 'terminate' | null>(null)

  const [projectForm] = Form.useForm()
  const [datasetForm] = Form.useForm()
  const [trainingForm] = Form.useForm()
  const [bigModelForm] = Form.useForm()
  const [modelForm] = Form.useForm()
  const [inferenceForm] = Form.useForm()
  const [reviewForm] = Form.useForm()
  const [memoryForm] = Form.useForm()
  const [memorySearchForm] = Form.useForm()
  const [reportForm] = Form.useForm()
  const [agentForm] = Form.useForm()
  const [llmConfigForm] = Form.useForm()
  const [agentSettingForm] = Form.useForm()
  const [agentTaskForm] = Form.useForm()

  const selectedProject = useMemo(
    () => projects.find((project) => project.project_id === selectedProjectId),
    [projects, selectedProjectId]
  )
  const latestDataset = datasets[0]
  const latestDatasetReady = latestDataset?.status === 'validated'
  const championModel = models.find((model) => model.stage === 'champion') ?? models[0]
  const candidateModels = models.filter((model) => ['candidate', 'staging', 'champion'].includes(model.stage))
  const downloadedBigModels = modelAssetTasks.filter((task) => task.task_type === 'download' && task.status === 'succeeded')
  const fineTunedBigModels = modelAssetTasks.filter((task) => task.task_type === 'finetune' && task.status === 'succeeded')
  const activeOrchestrator = orchestrators.find((item) => item.orchestrator_key === activeOrchestratorKey) ?? orchestrators[0]
  const activeOrchestrationRun =
    selectedOrchestrationRun?.orchestrator_key === activeOrchestrator?.orchestrator_key
      ? selectedOrchestrationRun
      : orchestrationRuns.find((item) => item.orchestrator_key === activeOrchestrator?.orchestrator_key)
  const defaultLlmConfig = llmConfigs.find((config) => config.is_default) ?? llmConfigs[0]

  function modelLabel(modelId?: string) {
    const model = models.find((item) => item.model_version_id === modelId)
    return model ? `${model.name} / ${model.version} / ${model.stage}` : shortId(modelId)
  }

  function inferenceResultForReview(task: ReviewTask) {
    return inferenceResults.find((result) => result.inference_result_id === task.inference_result_id)
  }

  function predictedLabel(result?: InferenceResult) {
    const firstDefect = result?.defects?.[0]
    const label = firstDefect?.label
    if (typeof label !== 'string' || !label.trim()) return '-'
    return label === 'mock_defect' ? '旧结果未记录' : label
  }

  function selectedKeys(scope: string) {
    return selectedRowKeys[scope] ?? []
  }

  function setSelection(scope: string, keys: Key[]) {
    setSelectedRowKeys((current) => ({ ...current, [scope]: keys.map(String) }))
  }

  function clearSelection(scope: string) {
    setSelectedRowKeys((current) => ({ ...current, [scope]: [] }))
  }

  function rowSelection(scope: string) {
    return {
      selectedRowKeys: selectedKeys(scope),
      onChange: (keys: Key[]) => setSelection(scope, keys),
      selections: true
    }
  }

  function isSelected(scope: string, key: string | undefined) {
    return !!key && selectedKeys(scope).includes(key)
  }

  function toggleSelection(scope: string, key: string | undefined, checked: boolean) {
    if (!key) return
    const current = new Set(selectedKeys(scope))
    if (checked) current.add(key)
    else current.delete(key)
    setSelection(scope, Array.from(current))
  }

  function toggleAllSelection(scope: string, keys: string[], checked: boolean) {
    setSelection(scope, checked ? keys : [])
  }

  async function batchDelete(scope: string, label: string, endpoint: (key: string) => string) {
    const keys = selectedKeys(scope)
    if (!keys.length) return message.warning(`请先勾选要删除的${label}`)
    if (!window.confirm(`确认删除选中的 ${keys.length} 条${label}吗？该操作会按依赖关系删除关联数据。`)) return
    const result = await runTask(async () => {
      for (const key of keys) {
        await apiDelete(endpoint(key))
      }
      return true
    }, `已删除 ${keys.length} 条${label}`)
    if (result) {
      clearSelection(scope)
      setDetail(undefined)
      await loadProjectData()
    }
  }

  function BulkDeleteBar({ scope, label, endpoint }: { scope: string; label: string; endpoint: (key: string) => string }) {
    const count = selectedKeys(scope).length
    return (
      <div className="bulk-toolbar">
        <span>{count ? `已选择 ${count} 条${label}` : `勾选后可批量删除${label}`}</span>
        <Button danger size="small" icon={<Trash2 size={14} />} disabled={!count || busy} onClick={() => batchDelete(scope, label, endpoint)}>
          批量删除
        </Button>
      </div>
    )
  }

  function CardBulkDeleteBar({ scope, label, keys, endpoint }: { scope: string; label: string; keys: string[]; endpoint: (key: string) => string }) {
    const count = selectedKeys(scope).length
    const checked = keys.length > 0 && count === keys.length
    const indeterminate = count > 0 && count < keys.length
    return (
      <div className="bulk-toolbar">
        <Checkbox checked={checked} indeterminate={indeterminate} onChange={(event) => toggleAllSelection(scope, keys, event.target.checked)}>
          {count ? `已选择 ${count} 条${label}` : `全选本页${label}`}
        </Checkbox>
        <Button danger size="small" icon={<Trash2 size={14} />} disabled={!count || busy} onClick={() => batchDelete(scope, label, endpoint)}>
          批量删除
        </Button>
      </div>
    )
  }

  async function runTask<T>(task: () => Promise<T>, success?: string): Promise<T | undefined> {
    setBusy(true)
    try {
      const result = await task()
      if (success && result !== undefined) message.success(success)
      return result
    } catch (error) {
      message.error(error instanceof Error ? error.message : '操作失败')
      return undefined
    } finally {
      setBusy(false)
    }
  }

  async function runAgentTaskWithFallback<T>(
    task: (allowRuleFallback: boolean) => Promise<T>,
    success: string,
    fallbackQuestion: string
  ): Promise<T | undefined> {
    setBusy(true)
    try {
      const result = await task(false)
      message.success(success)
      return result
    } catch (error) {
      const reason = error instanceof Error ? error.message : '智能体没有返回有效响应。'
      setBusy(false)
      const confirmed = window.confirm(`${reason}\n\n是否改用系统固定规则生成？`)
      if (!confirmed) {
        message.error(reason)
        return undefined
      }
      setBusy(true)
      try {
        const result = await task(true)
        message.warning(fallbackQuestion)
        message.success(success)
        return result
      } catch (fallbackError) {
        message.error(fallbackError instanceof Error ? fallbackError.message : '固定规则生成失败')
        return undefined
      } finally {
        setBusy(false)
      }
    } finally {
      setBusy(false)
    }
  }

  async function loadProjects() {
    const rows = await apiGet<Project[]>('/api/v1/projects')
    setProjects(rows)
    if (!selectedProjectId && rows.length) setSelectedProjectId(rows[0].project_id)
  }

  async function loadProjectData(projectId = selectedProjectId) {
    if (!projectId) return
    const [datasetRows, planRows, runRows, assetRows, modelRows, jobRows, taskRows, memoryRows, reportRows, llmRows, settingRows, statusRows, toolRows, orchestratorRows, orchestrationRunRows] = await Promise.all([
      apiGet<DatasetVersion[]>(`/api/v1/datasets?project_id=${projectId}`),
      apiGet<GeneratedPlan[]>(`/api/v1/training/plan-records?project_id=${projectId}`),
      apiGet<TrainingRun[]>(`/api/v1/training/runs?project_id=${projectId}`),
      apiGet<ModelAssetTask[]>(`/api/v1/training/model-tasks?project_id=${projectId}`),
      apiGet<ModelVersion[]>(`/api/v1/models?project_id=${projectId}`),
      apiGet<InferenceJob[]>(`/api/v1/inference/jobs?project_id=${projectId}`),
      apiGet<ReviewTask[]>(`/api/v1/review/tasks?project_id=${projectId}`),
      apiGet<MemoryItem[]>(`/api/v1/memory?project_id=${projectId}`),
      apiGet<ReportJob[]>(`/api/v1/reports?project_id=${projectId}`),
      apiGet<LLMConfig[]>('/api/v1/agents/llm-configs'),
      apiGet<AgentSetting[]>('/api/v1/agents/settings'),
      apiGet<AgentRuntimeStatus[]>('/api/v1/agents/settings/status'),
      apiGet<AgentToolSpec[]>('/api/v1/agents/tools'),
      apiGet<OrchestratorDefinition[]>('/api/v1/agents/orchestrators'),
      apiGet<OrchestrationRun[]>(`/api/v1/agents/orchestrations?project_id=${projectId}`)
    ])
    setDatasets(datasetRows)
    setPlanRecords(planRows)
    setTrainingRuns(runRows)
    setModelAssetTasks(assetRows)
    setModels(modelRows)
    setInferenceJobs(jobRows)
    setReviewTasks(taskRows)
    setMemories(memoryRows)
    setReports(reportRows)
    setLlmConfigs(llmRows)
    setAgentSettings(settingRows)
    setAgentStatuses(statusRows)
    setAgentTools(toolRows)
    setOrchestrators(orchestratorRows)
    setOrchestrationRuns(orchestrationRunRows)
    setSelectedOrchestrationRun((current) =>
      current ? orchestrationRunRows.find((row) => row.orchestration_run_id === current.orchestration_run_id) ?? orchestrationRunRows[0] : orchestrationRunRows[0]
    )
    const latestTrainingPlan = planRows.find((row) => row.plan_type === 'small_model_training')
    const latestBigModelPlan = planRows.find((row) => row.plan_type === 'big_model_finetune')
    const latestDatasetConfigPlan = planRows.find((row) => row.plan_type === 'dataset_config')
    setTrainingPlan(latestTrainingPlan ? normalizeTrainingPlanPayload(latestTrainingPlan.payload) : undefined)
    setBigModelPlan(latestBigModelPlan ? normalizeBigModelPlanPayload(latestBigModelPlan.payload) : undefined)
    setDatasetConfigPlan(latestDatasetConfigPlan ? (latestDatasetConfigPlan.payload as unknown as DatasetConfigPlan) : undefined)
    if (jobRows.length) {
      const resultGroups = await Promise.all(
        jobRows.slice(0, 20).map((job) => apiGet<InferenceResult[]>(`/api/v1/inference/jobs/${job.inference_job_id}/results`).catch(() => []))
      )
      setInferenceResults(resultGroups.flat())
    } else {
      setInferenceResults([])
    }
  }

  async function refreshAll() {
    await runTask(async () => {
      await loadProjects()
      await loadProjectData()
    })
  }

  function closeAction() {
    setAction(undefined)
    setMappingDataset(undefined)
    setAgentSettingProvider(undefined)
    setEditingLlmConfig(undefined)
  }

  function openProjectModal() {
    setProjectModalOpen(true)
  }

  function closeProjectModal() {
    setProjectModalOpen(false)
  }

  function addLabelRow() {
    setLabelRows((rows) => [...rows, { key: nextKey(), name: '', code: '' }])
  }

  function updateLabelRow(key: string, field: keyof Omit<LabelRow, 'key'>, value: string) {
    setLabelRows((rows) => rows.map((row) => (row.key === key ? { ...row, [field]: value } : row)))
  }

  function removeLabelRow(key: string) {
    setLabelRows((rows) => (rows.length > 1 ? rows.filter((row) => row.key !== key) : rows))
  }

  function resetDatasetUploadState() {
    setDatasetFiles([])
    setUploadedFileCount(0)
    setDatasetUploadId(undefined)
    datasetUploadIdRef.current = undefined
    setDatasetUploadProgress(null)
    setDatasetUploadStage('')
    setDatasetUploadStatus('idle')
    setDatasetIntakeAnalysis(undefined)
    setSelectedDatasetIntakeOptionId(undefined)
    setPendingDatasetUpload(undefined)
    uploadCursorRef.current = 0
    uploadStopModeRef.current = null
    uploadAbortRef.current = null
  }

  function selectDatasetFiles(files: FileList | null) {
    setDatasetFiles(Array.from(files ?? []))
    setUploadedFileCount(0)
    setDatasetUploadId(undefined)
    datasetUploadIdRef.current = undefined
    setDatasetUploadStatus('idle')
    setDatasetIntakeAnalysis(undefined)
    setSelectedDatasetIntakeOptionId(undefined)
    setPendingDatasetUpload(undefined)
    setDatasetUploadProgress(null)
    setDatasetUploadStage('')
    uploadCursorRef.current = 0
    uploadStopModeRef.current = null
  }

  function selectInferenceFiles(files: FileList | null) {
    const imageFiles = Array.from(files ?? []).filter((file) => /\.(jpe?g|png|bmp|webp)$/i.test(file.name))
    setInferenceFiles(imageFiles)
    setInferenceUploadProgress(null)
    setInferenceUploadStage('')
  }

  function pauseDatasetUpload() {
    if (datasetUploadStatus !== 'uploading') return
    uploadStopModeRef.current = 'pause'
    uploadAbortRef.current?.abort()
  }

  async function terminateDatasetUpload() {
    uploadStopModeRef.current = 'terminate'
    uploadAbortRef.current?.abort()
    const uploadId = datasetUploadIdRef.current ?? datasetUploadId
    if (datasetUploadStatus !== 'uploading' && selectedProject && uploadId) {
      await apiDelete(`/api/v1/datasets/upload/${selectedProject.project_id}/${uploadId}`).catch(() => undefined)
      resetDatasetUploadState()
      message.info('上传已终止。')
    }
  }

  async function discardDatasetIntake() {
    if (!selectedProject) return
    const uploadId = datasetUploadIdRef.current ?? datasetUploadId
    if (uploadId) await apiDelete(`/api/v1/datasets/upload/${selectedProject.project_id}/${uploadId}`).catch(() => undefined)
    resetDatasetUploadState()
    message.info('已清理本次临时上传数据。')
  }

  function resumeDatasetUpload() {
    if (datasetUploadStatus !== 'paused') return
    datasetForm.submit()
  }

  async function uploadDatasetFiles(projectId: string): Promise<DatasetUploadResponse | undefined> {
    if (!datasetFiles.length) {
      message.warning('请先选择本地数据集文件夹或 ZIP 压缩包')
      return undefined
    }
    const uploadId = datasetUploadIdRef.current ?? datasetUploadId ?? nextKey()
    datasetUploadIdRef.current = uploadId
    setDatasetUploadId(uploadId)
    setDatasetUploadStatus('uploading')
    setDatasetUploadStage('正在上传数据集')
    setDatasetUploadProgress(Math.round((uploadCursorRef.current / datasetFiles.length) * 100))
    uploadStopModeRef.current = null

    for (let index = uploadCursorRef.current; index < datasetFiles.length; index += 1) {
      const file = datasetFiles[index]
      const relativePath = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name
      const body = new FormData()
      body.append('project_id', projectId)
      body.append('upload_id', uploadId)
      body.append('relative_path', relativePath)
      body.append('file', file, relativePath)
      const controller = new AbortController()
      uploadAbortRef.current = controller
      setDatasetUploadStage(`正在上传 ${index + 1}/${datasetFiles.length}：${file.name}`)
      try {
        await apiPostFormWithProgress(
          '/api/v1/datasets/upload-file',
          body,
          (percent) => setDatasetUploadProgress(Math.round(((index + percent / 100) / datasetFiles.length) * 100)),
          controller.signal,
          FILE_UPLOAD_TIMEOUT_MS
        )
      } catch (error) {
        uploadAbortRef.current = null
        if (error instanceof DOMException && error.name === 'AbortError') {
          if (uploadStopModeRef.current === 'terminate') {
            await apiDelete(`/api/v1/datasets/upload/${projectId}/${uploadId}`).catch(() => undefined)
            resetDatasetUploadState()
            message.info('上传已终止。')
          } else {
            setDatasetUploadStatus('paused')
            setDatasetUploadStage(`已暂停，已完成 ${uploadCursorRef.current}/${datasetFiles.length} 个文件`)
            message.info('上传已暂停。')
          }
          return undefined
        }
        throw error
      }
      uploadAbortRef.current = null
      uploadCursorRef.current = index + 1
      setUploadedFileCount(index + 1)
    }

    setDatasetUploadStatus('checking')
    setDatasetUploadStage('正在整理上传文件')
    setDatasetUploadProgress(100)
    return apiPost<DatasetUploadResponse>('/api/v1/datasets/upload-finalize', {
      project_id: projectId,
      upload_id: uploadId
    })
  }

  useEffect(() => {
    runTask(loadProjects)
  }, [])

  useEffect(() => {
    if (selectedProjectId) runTask(() => loadProjectData(selectedProjectId))
  }, [selectedProjectId])

  useEffect(() => {
    if (!selectedProjectId || !['training', 'models'].includes(activeTab)) return undefined
    if (!trainingRuns.some((run) => isTrainingActive(run.status)) && !modelAssetTasks.some((task) => isTrainingActive(task.status))) return undefined
    const timer = window.setInterval(() => {
      loadProjectData(selectedProjectId).catch((error) => {
        console.warn('刷新训练状态失败', error)
      })
    }, 3000)
    return () => window.clearInterval(timer)
  }, [activeTab, selectedProjectId, trainingRuns, modelAssetTasks])

  async function createProject(values: { name: string; task_type: string; object_type: string }) {
    const name = values.name.trim()
    if (!name) {
      message.warning('请输入项目名称')
      return
    }
    if (projects.some((project) => project.name.trim().toLowerCase() === name.toLowerCase())) {
      message.warning(`项目名称已存在：${name}`)
      return
    }
    const created = await runTask(
      () =>
        apiPost<Project>('/api/v1/projects', {
          name,
          object_type: values.object_type,
          task_type: values.task_type,
          labels: [],
          description: ''
        }),
      '项目已创建'
    )
    if (created) {
      projectForm.resetFields()
      closeProjectModal()
      await loadProjects()
      setSelectedProjectId(created.project_id)
    }
  }

  function deleteProject(project: Project) {
    const confirmed = window.confirm(`确认删除「${project.name}」吗？该项目下的数据集缓存、训练记录、推理记录和报告也会一起删除。`)
    if (!confirmed) return
    runTask(async () => {
      await apiDelete<{ removed_paths: string[] }>(`/api/v1/projects/${project.project_id}`)
      const remaining = projects.filter((item) => item.project_id !== project.project_id)
      const nextProjectId = remaining[0]?.project_id
      const deletedSelectedProject = selectedProjectId === project.project_id
      setProjects(remaining)
      if (deletedSelectedProject) {
        setSelectedProjectId(nextProjectId)
        setDatasets([])
        setDatasetReport(undefined)
        setDatasetProfile(undefined)
        setTrainingPlan(undefined)
        setBigModelPlan(undefined)
        setPlanRecords([])
        setTrainingRuns([])
        setModelAssetTasks([])
        setModels([])
        setInferenceJobs([])
        setInferenceResults([])
        setReviewTasks([])
        setMemories([])
        setReports([])
        setAgentRun(undefined)
      }
      await loadProjects()
      const projectIdToReload = deletedSelectedProject ? nextProjectId : selectedProjectId
      if (projectIdToReload) await loadProjectData(projectIdToReload)
      return true
    }, '项目已删除')
  }

  async function createDataset(values: { name: string }) {
    if (!selectedProject) return
    if (!datasetFiles.length) {
      message.warning('请先选择本地数据集文件夹或 ZIP 压缩包')
      return
    }
    await runTask(
      async () => {
        const upload = await uploadDatasetFiles(selectedProject.project_id)
        if (!upload) return undefined
        setDatasetUploadStatus('analyzing')
        setDatasetUploadStage('系统固定规则正在识别目录结构与标注方式')
        try {
          const analysis = await apiPost<DatasetIntakeAnalysis>('/api/v1/datasets/analyze-upload', {
            project_id: selectedProject.project_id,
            upload_id: datasetUploadIdRef.current
          })
          setPendingDatasetUpload(upload)
          setDatasetIntakeAnalysis(analysis)
          setSelectedDatasetIntakeOptionId(analysis.options.find((option) => option.recommended)?.option_id ?? analysis.options[0]?.option_id)
          setDatasetUploadStatus('awaiting_confirmation')
          setDatasetUploadStage('固定规则分析已完成，请确认接入方案')
          return undefined
        } catch (error) {
          const uploadId = datasetUploadIdRef.current
          if (uploadId) await apiDelete(`/api/v1/datasets/upload/${selectedProject.project_id}/${uploadId}`).catch(() => undefined)
          setDatasetUploadId(undefined)
          datasetUploadIdRef.current = undefined
          uploadCursorRef.current = 0
          setUploadedFileCount(0)
          setDatasetUploadProgress(null)
          setDatasetUploadStatus('idle')
          setDatasetUploadStage('数据集检查未通过，已清理本次上传缓存')
          throw error
        }
      },
      undefined
    )
  }

  async function confirmDatasetIntake(values: { name: string }) {
    if (!selectedProject || !datasetIntakeAnalysis || !pendingDatasetUpload) return
    const option = datasetIntakeAnalysis.options.find((item) => item.option_id === selectedDatasetIntakeOptionId)
    if (!option) return message.warning('请先选择一个接入方案。')
    const dataset = await runTask(
      async () => {
        setDatasetUploadStatus('checking')
        setDatasetUploadStage('正在按确认方案登记并进行健康检查')
        try {
          return await apiPost<DatasetVersion>('/api/v1/datasets', {
            project_id: selectedProject.project_id,
            name: values.name,
            source_uri: pendingDatasetUpload.source_uri,
            task_type: option.task_type,
            labels: option.labels,
            label_mode: option.label_mode,
            label_map: option.label_map
          })
        } catch (error) {
          throw error
        }
      },
      '数据集已按确认的固定规则方案完成准入并登记'
    )
    if (dataset) {
      const profile = await apiGet<DatasetProfile>(`/api/v1/datasets/${dataset.dataset_version_id}/profile`)
      setDatasetProfile(profile)
      datasetForm.resetFields()
      setDatasetFiles([])
      setDatasetUploadId(undefined)
      datasetUploadIdRef.current = undefined
      uploadCursorRef.current = 0
      setUploadedFileCount(0)
      setDatasetUploadProgress(100)
      setDatasetUploadStage('上传与检查完成')
      setDatasetUploadStatus('done')
      closeAction()
      await loadProjectData()
      setDetail({
        title: '数据准入检查已通过',
        content: (
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="数据集版本">{dataset.name}</Descriptions.Item>
            <Descriptions.Item label="任务类型">{taskTypeText(dataset.task_type)}</Descriptions.Item>
            <Descriptions.Item label="样本数">{profile.dataset_size}</Descriptions.Item>
            <Descriptions.Item label="类别分布">
              <ClassDistribution distribution={profile.class_distribution} />
            </Descriptions.Item>
          </Descriptions>
        )
      })
    }
  }

  function openLabelMapping(row: DatasetVersion) {
    const rows = row.label_map.length ? row.label_map : row.labels.map((code) => ({ code, name: code }))
    setMappingDataset(row)
    setLabelRows(rows.length ? rows.map((item) => ({ key: nextKey(), code: item.code, name: item.name })) : createEmptyLabelRows())
    setAction('labelMapping')
  }

  function openAgentSettingForConfig(config: LLMConfig) {
    const selectedSetting =
      agentSettings.find((setting) => setting.provider_config_id === config.config_id) ??
      agentSettings.find((setting) => setting.agent_key === 'training_plan_agent') ??
      agentSettings[0]
    setAgentSettingProvider(config)
    setAgentRuntimeType('api')
    if (selectedSetting) {
      agentSettingForm.setFieldsValue({
        ...selectedSetting,
        provider_config_id: config.config_id,
        runtime_type: 'api'
      })
    } else {
      agentSettingForm.setFieldsValue({
        agent_key: 'training_plan_agent',
        provider_config_id: config.config_id,
        runtime_type: 'api',
        local_service_type: '',
        local_base_url: '',
        local_model_name: '',
        local_model_path: '',
        enabled: true,
        system_prompt: '',
        notes: ''
      })
    }
    setAction('agentSetting')
  }

  function openAgentSetting(setting: AgentSetting) {
    setAgentSettingProvider(undefined)
    setAgentRuntimeType(setting.runtime_type === 'local_fastapi' || setting.runtime_type === 'local_model' ? setting.runtime_type : 'api')
    agentSettingForm.setFieldsValue(setting)
    setAction('agentSetting')
  }

  function openLlmConfigEditor(config: LLMConfig) {
    setEditingLlmConfig(config)
    llmConfigForm.setFieldsValue({
      name: config.name,
      provider: config.provider,
      model_name: config.model_name,
      base_url: config.base_url,
      api_key: '',
      enabled: config.enabled,
      is_default: config.is_default,
      monthly_budget_cny: config.monthly_budget_cny,
      notes: config.notes
    })
    setAction('llmConfig')
  }

  async function saveLabelMapping() {
    if (!mappingDataset) return
    const rawRows = labelRows.map((row) => ({ name: row.name.trim(), code: row.code.trim() }))
    const incompleteRows = rawRows.filter((row) => (row.name && !row.code) || (!row.name && row.code))
    if (incompleteRows.length) {
      message.warning('标签映射需要同时填写代号和名称')
      return
    }
    const mappingRows = rawRows.filter((row) => row.name && row.code)
    const duplicateCodes = mappingRows.map((row) => row.code).filter((code, index, all) => all.indexOf(code) !== index)
    if (duplicateCodes.length) {
      message.warning(`标签代号不能重复：${Array.from(new Set(duplicateCodes)).join('、')}`)
      return
    }
    const updated = await runTask(
      () =>
        apiPut<DatasetVersion>(`/api/v1/datasets/${mappingDataset.dataset_version_id}/label-map`, {
          label_map: mappingRows
        }),
      mappingRows.length ? '标签映射已保存' : '已保留原始标签输出'
    )
    if (updated) {
      const profile = await apiGet<DatasetProfile>(`/api/v1/datasets/${updated.dataset_version_id}/profile`)
      setDatasetProfile(profile)
      setLabelRows(createEmptyLabelRows())
      closeAction()
      await loadProjectData()
      setDetail({
        title: '标签映射已更新',
        content: (
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="数据集版本">{updated.name}</Descriptions.Item>
            <Descriptions.Item label="映射状态">{updated.label_map.length} 条映射已保存</Descriptions.Item>
          </Descriptions>
        )
      })
    }
  }

  function deleteDataset(row: DatasetVersion) {
    if (!busy) setDatasetPendingDeletion(row)
  }

  async function confirmDatasetDeletion() {
    const dataset = datasetPendingDeletion
    if (!dataset) return
    const result = await runTask(
      () => apiDelete<{ removed_paths: string[] }>(`/api/v1/datasets/${dataset.dataset_version_id}`),
      '数据集版本已删除'
    )
    if (result) {
      if (datasetProfile?.dataset_version_id === dataset.dataset_version_id) setDatasetProfile(undefined)
      if (datasetReport?.dataset_version_id === dataset.dataset_version_id) setDatasetReport(undefined)
      setDatasetPendingDeletion(undefined)
      await loadProjectData()
    }
  }

  async function validateDataset(datasetId?: string) {
    const id = datasetId ?? latestDataset?.dataset_version_id
    if (!id) return message.warning('请先提交并检查数据集')
    await runTask(async () => {
      const report = await apiPost<DatasetValidationReport>(`/api/v1/datasets/${id}/validate`, {})
      const profile = await apiGet<DatasetProfile>(`/api/v1/datasets/${id}/profile`)
      setDatasetReport(report)
      setDatasetProfile(profile)
      setDetail({
        title: '数据体检结果',
        content: (
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="识别格式">{report.detected_format}</Descriptions.Item>
            <Descriptions.Item label="图片数">{report.total_images}</Descriptions.Item>
            <Descriptions.Item label="类别分布">
              <ClassDistribution distribution={report.class_distribution} />
            </Descriptions.Item>
            <Descriptions.Item label="Manifest">{report.manifest_uri ?? '-'}</Descriptions.Item>
            <Descriptions.Item label="风险提示">{report.warnings.join('；') || '无'}</Descriptions.Item>
          </Descriptions>
        )
      })
    }, '数据体检完成')
  }

  async function generateDatasetConfigPlan() {
    if (!selectedProject || !latestDataset) return message.warning('请先选择项目并提交数据集')
    let profile = datasetProfile
    if (!profile || profile.dataset_version_id !== latestDataset.dataset_version_id) {
      profile = await apiGet<DatasetProfile>(`/api/v1/datasets/${latestDataset.dataset_version_id}/profile`)
      setDatasetProfile(profile)
    }
    const plan = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<DatasetConfigPlan>(`/api/v1/datasets/${latestDataset.dataset_version_id}/config-plan`, {
          project_id: selectedProject.project_id,
          dataset_version_id: latestDataset.dataset_version_id,
          target_train_ratio: 0.7,
          target_val_ratio: 0.2,
          target_head_ratio: 0.7,
          target_middle_ratio: 0.2,
          augmentation_level: 'balanced',
          allow_rule_fallback: allowRuleFallback
        }),
      '数据集配置方案已生成',
      '已按你的确认使用固定规则生成数据集配置方案。'
    )
    if (!plan) return
    setDatasetConfigPlan(plan)
    setDetail({ title: '数据集配置方案', content: <DatasetConfigPlanDetail plan={plan} /> })
    await loadProjectData()
  }

  async function processDataset() {
    if (!selectedProject || !latestDataset) return message.warning('请先选择项目并提交数据集')
    if (!window.confirm('确认执行数据集划分吗？系统会生成独立的 train/val/holdout 与 head/middle/tail 目录，不会改动原始上传数据。')) return
    const result = await runTask(
      () =>
        apiPost<DatasetProcessResult>(`/api/v1/datasets/${latestDataset.dataset_version_id}/process`, {
          project_id: selectedProject.project_id,
          train_ratio: 0.7,
          val_ratio: 0.2,
          head_ratio: 0.7,
          middle_ratio: 0.2,
          seed: 42
        }),
      '数据集划分完成'
    )
    if (!result) return
    setDatasetProcessResult(result)
    setDetail({ title: '数据集处理结果', content: <DatasetProcessDetail result={result} /> })
  }

  async function augmentDataset() {
    if (!selectedProject || !latestDataset) return message.warning('请先选择项目并提交数据集')
    if (!window.confirm('确认执行轻量数据增强吗？增强结果会保存到独立目录，不会自动并入训练集。')) return
    const result = await runTask(
      () =>
        apiPost<DatasetAugmentResult>(`/api/v1/datasets/${latestDataset.dataset_version_id}/augment`, {
          project_id: selectedProject.project_id,
          mode: 'balanced',
          max_per_class: 20,
          seed: 42
        }),
      '数据增强完成'
    )
    if (!result) return
    setDatasetAugmentResult(result)
    setDetail({ title: '数据增强结果', content: <DatasetAugmentDetail result={result} /> })
  }

  async function openGenerationPlaceholder() {
    if (!latestDataset) return message.warning('请先提交并检查数据集')
    const result = await runTask(() =>
      apiGet<DatasetGenerationPlaceholder>(`/api/v1/datasets/${latestDataset.dataset_version_id}/generation-placeholder`)
    )
    if (result) setDetail({ title: '生成模型扩增预留', content: <DatasetGenerationPlaceholderDetail result={result} /> })
  }

  async function createTrainingPlan(values: { gpu_count: number; gpu_memory_gb: number; latency_mode: string }) {
    if (!selectedProject || !latestDataset) return message.warning('请先选择项目并提交数据集')
    if (!latestDatasetReady) return message.warning('数据集尚未通过准入检查，不能生成训练方案')
    let profile = datasetProfile
    if (!profile || profile.dataset_version_id !== latestDataset.dataset_version_id) {
      profile = await apiGet<DatasetProfile>(`/api/v1/datasets/${latestDataset.dataset_version_id}/profile`)
      setDatasetProfile(profile)
    }
    const plan = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<TrainingPlan>('/api/v1/training/plans', {
          project_id: selectedProject.project_id,
          dataset_version_id: latestDataset.dataset_version_id,
          task_type: selectedProject.task_type,
          dataset_profile: profile,
          resource_profile: {
            cpu_cores: 8,
            memory_gb: 16,
            gpu_count: values.gpu_count ?? 0,
            gpu_memory_gb: values.gpu_memory_gb ?? 0
          },
          latency_mode: values.latency_mode,
          business_priority: 'quality',
          allow_rule_fallback: allowRuleFallback
        }),
      '训练方案已生成',
      '已按你的确认使用固定规则生成训练方案。'
    )
    if (plan) {
      setTrainingPlan(plan)
      closeAction()
      setDetail({ title: '训练方案', content: <TrainingPlanDetail plan={plan} /> })
      await loadProjectData()
    }
  }

  async function startTrainingRun() {
    if (!selectedProject || !latestDataset || !trainingPlan) return message.warning('请先生成训练方案')
    const epochs = String(trainingPlan.hyperparameters?.epochs ?? '-')
    if (!window.confirm(`确认启动小模型训练吗？\n\n模型：${trainingPlan.recommended_models.map((item) => item.name).join('，') || '-'}\n训练轮数：${epochs}\n\n启动后会占用服务器 CPU/GPU 资源。`)) return
    const ready = await checkEnvironment({
      task_type: 'small_model_training',
      required_disk_gb: 10,
      required_gpu_memory_gb: selectedProject.task_type === 'classification' ? 4 : 8
    })
    if (!ready) return
    await runTask(
      () =>
        apiPost<TrainingRun>('/api/v1/training/runs', {
          project_id: selectedProject.project_id,
          dataset_version_id: latestDataset.dataset_version_id,
          training_plan: trainingPlan,
          dry_run: false
        }),
      '训练任务已启动'
    )
    await loadProjectData()
  }

  async function checkEnvironment(values: { task_type: string; required_disk_gb: number; required_gpu_memory_gb: number; command?: string }) {
    const result = await runTask(() =>
      apiPost<EnvironmentCheckResult>('/api/v1/training/environment-check', {
        project_id: selectedProject?.project_id,
        ...values
      })
    )
    if (!result) return false
    setDetail({ title: '环境评估结果', content: <EnvironmentCheckDetail result={result} /> })
    if (!result.ok) {
      message.warning('环境评估未通过，请处理后再启动任务')
      return false
    }
    if (result.status === 'warning') message.warning('环境存在风险，已给出建议，请确认后继续观察任务状态')
    return true
  }

  async function createModelAssetTask(taskType: 'download' | 'finetune') {
    if (!selectedProject || !bigModelPlan) return message.warning('请先生成大模型微调方案')
    const actionText = taskType === 'download' ? '下载大模型权重' : '启动大模型微调'
    if (
      !window.confirm(
        `确认${actionText}吗？\n\n模型：${bigModelPlan.recommended_model}\n预计显存：${bigModelPlan.estimated_vram_gb}GB\n${
          taskType === 'finetune' ? '\n微调会优先绑定本地模型库中已下载的基础模型，找不到时不会启动。' : ''
        }\n该操作可能占用较长时间和较多磁盘/显存资源。`
      )
    ) {
      return
    }
    const command = taskType === 'download' ? bigModelPlan.download_commands.join('\n') : bigModelPlan.fine_tune_commands.join('\n')
    const ready = await checkEnvironment({
      task_type: taskType === 'download' ? 'big_model_download' : 'big_model_finetune',
      required_disk_gb: taskType === 'download' ? Math.max(20, bigModelPlan.estimated_vram_gb) : 20,
      required_gpu_memory_gb: taskType === 'finetune' ? bigModelPlan.estimated_vram_gb : 0,
      command
    })
    if (!ready) return
    const task = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<ModelAssetTask>('/api/v1/training/model-tasks', {
          project_id: selectedProject.project_id,
          task_type: taskType,
          plan: bigModelPlan,
          allow_rule_fallback: allowRuleFallback
        }),
      taskType === 'download' ? '模型下载任务已启动' : '大模型微调任务已启动',
      '已按你的确认使用固定规则生成模型任务命令。'
    )
    if (!task) return
    await loadProjectData()
  }

  async function prepareBigModelFineTunePackage() {
    if (!selectedProject || !bigModelPlan) return message.warning('请先生成大模型微调方案')
    const pack = await runTask(
      () =>
        apiPost<BigModelFineTunePackage>('/api/v1/training/prepare-finetune-package', {
          project_id: selectedProject.project_id,
          plan: bigModelPlan
        }),
      '微调实验包已生成'
    )
    if (!pack) return
    setDetail({
      title: '大模型微调实验包',
      content: (
        <Space direction="vertical" size={12} className="wide">
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="实验包目录">{pack.package_dir}</Descriptions.Item>
            <Descriptions.Item label="SFT 数据">{pack.dataset_path}</Descriptions.Item>
            <Descriptions.Item label="样本数">{pack.sample_count}</Descriptions.Item>
            <Descriptions.Item label="说明文档">{pack.readme_path}</Descriptions.Item>
            <Descriptions.Item label="执行脚本">{pack.command_path || '未生成，请先下载基础模型或手动配置模型路径'}</Descriptions.Item>
            <Descriptions.Item label="本地基础模型">{pack.local_model_dir || '未检测到'}</Descriptions.Item>
          </Descriptions>
          <List size="small" bordered header="注意事项" dataSource={pack.notes} renderItem={(item) => <List.Item>{item}</List.Item>} />
        </Space>
      )
    })
    await loadProjectData()
  }

  async function pauseModelAssetTask(task: ModelAssetTask) {
    await runTask(() => apiPost<ModelAssetTask>(`/api/v1/training/model-tasks/${task.task_id}/pause`, {}), '任务已暂停')
    await loadProjectData()
  }

  async function resumeModelAssetTask(task: ModelAssetTask) {
    await runTask(() => apiPost<ModelAssetTask>(`/api/v1/training/model-tasks/${task.task_id}/resume`, {}), '任务已继续')
    await loadProjectData()
  }

  async function deleteModelAssetTask(task: ModelAssetTask) {
    if (!window.confirm(`确认删除任务「${shortId(task.task_id)}」及其目标目录缓存吗？`)) return
    await runTask(() => apiDelete(`/api/v1/training/model-tasks/${task.task_id}`), '任务已删除')
    await loadProjectData()
  }

  async function deletePlanRecord(row: GeneratedPlan) {
    if (!window.confirm(`确认删除已生成方案「${row.title}」吗？该操作只删除方案记录，不会删除训练任务或模型文件。`)) return
    const result = await runTask(() => apiDelete(`/api/v1/training/plan-records/${row.plan_id}`), '方案记录已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  function usePlanRecord(row: GeneratedPlan) {
    if (row.plan_type === 'big_model_finetune') {
      const plan = normalizeBigModelPlanPayload(row.payload)
      setBigModelPlan(plan)
      setActiveTab('training')
      setDetail({ title: row.title, content: <BigModelPlanDetail plan={plan} /> })
      message.success('已载入大模型方案，可以继续下载或微调')
      return
    }
    if (row.plan_type === 'dataset_config') {
      const plan = row.payload as unknown as DatasetConfigPlan
      setDatasetConfigPlan(plan)
      setActiveTab('dataset')
      setDetail({ title: row.title, content: <DatasetConfigPlanDetail plan={plan} /> })
      message.success('已载入数据集配置方案')
      return
    }
    const plan = normalizeTrainingPlanPayload(row.payload)
    setTrainingPlan(plan)
    setActiveTab('training')
    setDetail({ title: row.title, content: <TrainingPlanDetail plan={plan} /> })
    message.success('已载入小模型训练方案，可以继续启动训练')
  }

  async function createBigModelPlan(values: { gpu_count: number; gpu_memory_gb: number; goal: string; quality_priority: string }) {
    if (!selectedProject) return message.warning('请先选择项目')
    const plan = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<BigModelFineTunePlan>('/api/v1/training/big-model-plan', {
          project_id: selectedProject.project_id,
          gpu_count: values.gpu_count ?? 1,
          gpu_memory_gb: values.gpu_memory_gb ?? 24,
          goal: values.goal,
          local_only: true,
          quality_priority: values.quality_priority,
          allow_rule_fallback: allowRuleFallback
        }),
      '大模型微调方案已生成',
      '已按你的确认使用固定规则生成大模型方案。'
    )
    if (plan) {
      setBigModelPlan(plan)
      closeAction()
      setDetail({ title: '大模型微调方案', content: <BigModelPlanDetail plan={plan} /> })
      await loadProjectData()
    }
  }

  async function cancelTrainingRun(row: TrainingRun) {
    await runTask(() => apiPost<TrainingRun>(`/api/v1/training/runs/${row.training_run_id}/cancel`, {}), '训练任务已终止')
    await loadProjectData()
  }

  function deleteTrainingRun(row: TrainingRun) {
    const confirmed = window.confirm(`确认删除训练任务「${shortId(row.training_run_id)}」及其产物缓存吗？运行中的任务需要先终止。`)
    if (!confirmed) return
    runTask(async () => {
      message.loading({ content: '正在删除训练记录...', key: `delete-${row.training_run_id}` })
      const result = await apiDelete(`/api/v1/training/runs/${row.training_run_id}`)
      message.destroy(`delete-${row.training_run_id}`)
      await loadProjectData()
      return result
    }, '训练记录已删除')
  }

  async function importModel(values: { name: string; version: string; artifact_uri: string }) {
    if (!selectedProject) return
    await runTask(
      () =>
        apiPost<ModelVersion>('/api/v1/models/import', {
          project_id: selectedProject.project_id,
          name: values.name,
          version: values.version,
          task_type: selectedProject.task_type,
          artifact_uri: values.artifact_uri,
          manifest: {
            model: { name: values.name, version: values.version, task_type: selectedProject.task_type }
          },
          metrics: {}
        }),
      '模型已导入'
    )
    modelForm.resetFields()
    closeAction()
    await loadProjectData()
  }

  async function promoteModel(modelId: string) {
    await runTask(() => apiPost<ModelVersion>(`/api/v1/models/${modelId}/promote?target_stage=champion`, {}), '模型已晋级')
    await loadProjectData()
  }

  async function deleteModelVersion(row: ModelVersion) {
    if (!window.confirm(`确认删除模型版本「${row.name} / ${row.version}」吗？如果已有推理任务引用，系统会拒绝删除。`)) return
    const result = await runTask(() => apiDelete(`/api/v1/models/${row.model_version_id}`), '模型版本已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function deleteInferenceJob(row: InferenceJob) {
    if (!window.confirm(`确认删除推理任务「${shortId(row.inference_job_id)}」吗？关联的推理结果、复审任务和复审记忆会一起删除。`)) return
    const result = await runTask(() => apiDelete(`/api/v1/inference/jobs/${row.inference_job_id}`), '推理任务已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function deleteInferenceResult(row: InferenceResult) {
    if (!window.confirm(`确认删除这条推理结果吗？关联复审任务也会一起删除。`)) return
    const result = await runTask(() => apiDelete(`/api/v1/inference/results/${row.inference_result_id}`), '推理结果已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function deleteReviewTask(row: ReviewTask) {
    if (!window.confirm(`确认删除复审任务「${shortId(row.review_task_id)}」吗？已提交的复审决策和由此写入的记忆会一起删除。`)) return
    const result = await runTask(() => apiDelete(`/api/v1/review/tasks/${row.review_task_id}`), '复审任务已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function deleteMemoryItem(row: MemoryItem) {
    if (!window.confirm(`确认删除这条经验记忆吗？`)) return
    const result = await runTask(() => apiDelete(`/api/v1/memory/${row.memory_id}`), '经验记忆已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function deleteReportJob(row: ReportJob) {
    if (!window.confirm(`确认删除报告「${shortId(row.report_job_id)}」及其导出文件吗？`)) return
    const result = await runTask(() => apiDelete(`/api/v1/reports/${row.report_job_id}`), '报告已删除')
    if (result) {
      setDetail(undefined)
      await loadProjectData()
    }
  }

  async function createInferenceJob(values: { model_version_id: string }) {
    if (!selectedProject) return
    if (!inferenceFiles.length) return message.warning('请先选择待推理图片或图片文件夹')
    const job = await runTask(
      async () => {
        setInferenceUploadStage('正在上传待推理图片')
        setInferenceUploadProgress(0)
        const body = new FormData()
        body.append('project_id', selectedProject.project_id)
        inferenceFiles.forEach((file) => {
          const relativePath = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name
          body.append('files', file, relativePath)
        })
        const uploaded = await apiPostFormWithProgress<InferenceUploadResponse>(
          '/api/v1/inference/upload',
          body,
          (percent) => setInferenceUploadProgress(percent)
        )
        if (!uploaded.image_paths.length) throw new Error('未上传有效图片，请选择 jpg、png、bmp 或 webp 图片')
        setInferenceUploadStage(`上传完成，正在创建推理任务：${uploaded.file_count} 张图片`)
        return apiPost<InferenceJob>('/api/v1/inference/jobs', {
          project_id: selectedProject.project_id,
          model_version_id: values.model_version_id,
          image_paths: uploaded.image_paths,
          latency_mode: 'balanced'
        })
      },
      '推理任务已完成'
    )
    if (job) {
      inferenceForm.resetFields()
      setInferenceFiles([])
      setInferenceUploadProgress(100)
      setInferenceUploadStage('推理完成')
      closeAction()
      setInferenceResults(await apiGet<InferenceResult[]>(`/api/v1/inference/jobs/${job.inference_job_id}/results`))
      await loadProjectData()
    }
  }

  async function submitReview(values: { review_task_id: string; final_label: string; final_decision: string; comment: string }) {
    await runTask(
      () =>
        apiPost(`/api/v1/review/tasks/${values.review_task_id}/decision`, {
          decision_type: values.final_label ? 'modify_label' : 'confirm',
          final_label: values.final_label,
          final_decision: values.final_decision,
          comment: values.comment,
          reviewer: 'expert'
        }),
      '复审结论已提交'
    )
    reviewForm.resetFields()
    closeAction()
    await loadProjectData()
  }

  async function writeMemory(values: { memory_type: string; defect_type: string; content: string; tags: string }) {
    if (!selectedProject) return
    await runTask(
      () =>
        apiPost<MemoryItem>('/api/v1/memory', {
          project_id: selectedProject.project_id,
          memory_type: values.memory_type,
          defect_type: values.defect_type,
          content: values.content,
          expert_verified: true,
          tags: toLines(values.tags)
        }),
      '经验记忆已写入'
    )
    memoryForm.resetFields()
    closeAction()
    await loadProjectData()
  }

  async function searchMemory(values: { query_text: string }) {
    if (!selectedProject) return
    const hits = await runTask(() =>
      apiPost<MemoryHit[]>('/api/v1/memory/search', {
        project_id: selectedProject.project_id,
        query_text: values.query_text,
        top_k: 5
      })
    )
    if (hits) {
      closeAction()
      setDetail({ title: '记忆检索结果', content: <MemoryHits hits={hits} /> })
    }
  }

  async function createReport(values: { report_type: string; format: string }) {
    if (!selectedProject) return
    const report = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<ReportJob>('/api/v1/reports', {
          project_id: selectedProject.project_id,
          report_type: values.report_type,
          format: values.format,
          allow_rule_fallback: allowRuleFallback
        }),
      '报告已生成',
      '已按你的确认使用事实模板生成报告。'
    )
    if (report) {
      reportForm.resetFields()
      closeAction()
      setDetail({ title: '质量报告', content: <ReportDetail report={report} /> })
      await loadProjectData()
    }
  }

  async function saveLlmConfig(values: {
    name: string
    provider: string
    model_name: string
    base_url?: string
    api_key?: string
    enabled: boolean
    is_default: boolean
    monthly_budget_cny: number
    notes?: string
  }) {
    await runTask(
      () => {
        const payload = {
          ...values,
          api_key: values.api_key || undefined,
          monthly_budget_cny: values.monthly_budget_cny ?? 0
        }
        return editingLlmConfig
          ? apiPut<LLMConfig>(`/api/v1/agents/llm-configs/${editingLlmConfig.config_id}`, payload)
          : apiPost<LLMConfig>('/api/v1/agents/llm-configs', { ...payload, api_key: values.api_key || '' })
      },
      editingLlmConfig ? '模型 API 配置已更新' : '模型 API 配置已保存'
    )
    llmConfigForm.resetFields()
    closeAction()
    await loadProjectData()
  }

  async function testLlmConfig(row: LLMConfig) {
    const result = await runTask(() =>
      apiPost<{ ok: boolean; reply: string; estimated_cost_cny: number; error?: string }>(
        `/api/v1/agents/llm-configs/${row.config_id}/test`,
        { prompt: '请用一句中文确认工业质检智能体模型 API 可用。' }
      )
    )
    if (!result) return
    if (result.ok) {
      message.success(`连接成功，估算消耗 ${result.estimated_cost_cny} 元`)
      setDetail({ title: '模型 API 测试', content: <JsonBlock value={result} /> })
      await loadProjectData()
    } else {
      message.error(result.error || '连接失败')
    }
  }

  async function saveAgentSetting(values: {
    agent_key: string
    provider_config_id?: string
    runtime_type: string
    local_service_type?: string
    local_base_url?: string
    local_model_name?: string
    local_model_path?: string
    system_prompt: string
    enabled: boolean
    notes?: string
  }) {
    const runtimeType = values.runtime_type || 'api'
    const result = await runTask(
      () =>
        apiPut<AgentSetting>(`/api/v1/agents/settings/${values.agent_key}`, {
          provider_config_id: runtimeType === 'api' ? values.provider_config_id || null : null,
          runtime_type: runtimeType,
          local_service_type: runtimeType === 'local_fastapi' ? values.local_service_type || '' : '',
          local_base_url: runtimeType === 'local_fastapi' ? values.local_base_url || '' : '',
          local_model_name: runtimeType === 'api' ? '' : values.local_model_name || '',
          local_model_path: runtimeType === 'local_model' ? values.local_model_path || '' : '',
          system_prompt: values.system_prompt,
          enabled: values.enabled,
          notes: values.notes ?? ''
        }),
      '智能体配置已保存'
    )
    if (!result) return
    agentSettingForm.resetFields()
    closeAction()
    await loadProjectData()
  }

  async function startOrchestration(orchestrator: OrchestratorDefinition) {
    if (!selectedProject) {
      message.warning('请先选择一个质检项目。')
      return
    }
    const run = await runTask(
      () =>
        apiPost<OrchestrationRun>('/api/v1/agents/orchestrations', {
          project_id: selectedProject.project_id,
          orchestrator_key: orchestrator.orchestrator_key,
          title: `${orchestrator.display_name}：${selectedProject.name}`,
          user_requirement: orchestrator.purpose
        }),
      '编排任务已创建'
    )
    if (!run) return
    setSelectedOrchestrationRun(run)
    await loadProjectData()
  }

  async function runAgentSmokeTest(verifyExternalLlm = false) {
    const execute = async () => {
      const result = await runTask(
        () => apiPost<AgentSmokeTestResult>('/api/v1/agents/smoke-tests', { verify_external_llm: verifyExternalLlm }),
        verifyExternalLlm ? '真实模型连通性测试已完成' : '智能体安全冒烟测试已完成'
      )
      if (result) setAgentSmokeTest(result)
    }
    if (!verifyExternalLlm) {
      await execute()
      return
    }
    Modal.confirm({
      title: '确认调用真实模型 API？',
      content: '这会向已启用的模型 API 发送一条极短的连通性请求，并可能产生少量费用。不会启动训练或写入业务数据。',
      okText: '确认调用',
      cancelText: '取消',
      onOk: execute
    })
  }

  async function decideOrchestrationApproval(approvalRequestId: string, approved: boolean) {
    const run = await runTask(
      () =>
        apiPost<OrchestrationRun>(`/api/v1/agents/orchestrations/approvals/${approvalRequestId}`, {
          approved,
          decision_note: approved ? '已确认按 dry-run 编排继续。' : '人工拒绝该高风险步骤。'
        }),
      approved ? '审批已通过，编排继续执行' : '审批已拒绝，编排已停止'
    )
    if (!run) return
    setSelectedOrchestrationRun(run)
    await loadProjectData()
  }

  function deleteLlmConfig(row: LLMConfig) {
    const confirmed = window.confirm(`确认删除模型 API「${row.name}」吗？已绑定的智能体会回退到默认策略或本地配置。`)
    if (!confirmed) return
    runTask(async () => {
      await apiDelete(`/api/v1/agents/llm-configs/${row.config_id}`)
      await loadProjectData()
      return true
    }, '配置已删除')
  }

  async function executeAgentTask(values: { task_type: string; title: string; user_requirement: string; provider_config_id?: string }) {
    const task = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<AgentTask>('/api/v1/agents/tasks', {
          project_id: selectedProject?.project_id,
          task_type: values.task_type,
          title: values.title,
          user_requirement: values.user_requirement,
          provider_config_id: values.provider_config_id || undefined,
          allow_rule_fallback: allowRuleFallback,
          context: {
            selected_dataset: latestDataset?.dataset_version_id,
            champion_model: championModel?.model_version_id
          }
        }),
      '编排任务已完成',
      '已按你的确认使用固定规则完成智能体任务。'
    )
    if (task) {
      agentTaskForm.resetFields()
      closeAction()
      setDetail({ title: task.title, content: <AgentTaskDetail task={task} /> })
      await loadProjectData()
    }
  }

  async function chatAgent(values: { message: string }) {
    const run = await runAgentTaskWithFallback(
      (allowRuleFallback) =>
        apiPost<AgentRun>('/api/v1/agents/chat', {
          project_id: selectedProjectId,
          message: values.message,
          allow_rule_fallback: allowRuleFallback
        }),
      '智能体已响应',
      '已按你的确认使用本地规则完成智能体响应。'
    )
    if (run) {
      setAgentRun(run)
      closeAction()
    }
  }

  function openRecord(title: string, value: unknown) {
    setDetail({ title, content: <JsonBlock value={value} /> })
  }

  function openDatasetDetail(row: DatasetVersion) {
    setDetail({
      title: '数据集版本',
      content: (
        <Descriptions bordered column={1} size="small">
          <Descriptions.Item label="版本">{row.name}</Descriptions.Item>
          <Descriptions.Item label="来源">{String(row.source_uri).toLowerCase().endsWith('.zip') ? 'ZIP 上传' : '文件夹上传'}</Descriptions.Item>
          <Descriptions.Item label="命名方式">{row.label_mode === 'label_code' ? '标签代号 + 原始输出' : '类别名称 + 自动代号'}</Descriptions.Item>
          <Descriptions.Item label="状态">{row.status}</Descriptions.Item>
          <Descriptions.Item label="标签数量">{row.labels.length}</Descriptions.Item>
        </Descriptions>
      )
    })
  }

  const labelColumns: ColumnsType<LabelRow> = [
    {
      title: '中文标签',
      dataIndex: 'name',
      width: '44%',
      render: (_, row) => (
        <Input
          value={row.name}
          placeholder="例如：缺陷A"
          onChange={(event) => updateLabelRow(row.key, 'name', event.target.value)}
        />
      )
    },
    {
      title: '标签代号',
      dataIndex: 'code',
      width: '34%',
      render: (_, row) => (
        <Input
          value={row.code}
          placeholder="例如：D01"
          onChange={(event) => updateLabelRow(row.key, 'code', event.target.value)}
        />
      )
    },
    {
      title: '操作',
      width: 90,
      align: 'center',
      render: (_, row) => (
        <Tooltip title="删除这一行">
          <Button
            aria-label="删除标签"
            icon={<Trash2 size={15} />}
            disabled={labelRows.length <= 1}
            onClick={() => removeLabelRow(row.key)}
          />
        </Tooltip>
      )
    }
  ]

  const datasetColumns: ColumnsType<DatasetVersion> = [
    { title: '版本', dataIndex: 'name', width: 140 },
    {
      title: '来源',
      dataIndex: 'source_uri',
      width: 120,
      render: (value) => (String(value).toLowerCase().endsWith('.zip') ? 'ZIP 上传' : '文件夹上传')
    },
    {
      title: '命名方式',
      dataIndex: 'label_mode',
      width: 170,
      render: (value) => (value === 'label_code' ? '标签代号 + 原始输出' : '类别名称 + 自动代号')
    },
    { title: '状态', dataIndex: 'status', width: 130, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    {
      title: '操作',
      width: 250,
      render: (_, row) => (
        <Space size={6}>
          <Button
            size="small"
            onClick={(event) => {
              event.stopPropagation()
              validateDataset(row.dataset_version_id)
            }}
          >
            体检
          </Button>
          <Button
            size="small"
            onClick={(event) => {
              event.stopPropagation()
              openLabelMapping(row)
            }}
          >
            配置映射
          </Button>
          <Button
            size="small"
            danger
            onClick={(event) => {
              event.stopPropagation()
              deleteDataset(row)
            }}
          >
            删除缓存
          </Button>
        </Space>
      )
    }
  ]

  const modelColumns: ColumnsType<ModelVersion> = [
    { title: '模型', dataIndex: 'name', width: 150 },
    { title: '版本', dataIndex: 'version', width: 100 },
    { title: '阶段', dataIndex: 'stage', width: 120, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    {
      title: '操作',
      width: 230,
      render: (_, row) => (
        <Space size={6} onClick={(event) => event.stopPropagation()}>
          <Button size="small" onClick={() => promoteModel(row.model_version_id)}>
            晋级 champion
          </Button>
          <Button size="small" danger icon={<Trash2 size={14} />} onClick={() => deleteModelVersion(row)}>
            删除
          </Button>
        </Space>
      )
    }
  ]

  const inferenceColumns: ColumnsType<InferenceResult> = [
    { title: '图片', dataIndex: 'image_uri', ellipsis: true },
    { title: '预测类别', width: 110, render: (_, row) => <Tag>{predictedLabel(row)}</Tag> },
    { title: '质检判定', dataIndex: 'decision', width: 110, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    { title: '置信度', dataIndex: 'small_model_confidence', width: 100, render: (value) => Number(value).toFixed(3) },
    { title: '风险', dataIndex: 'risk_score', width: 90, render: (value) => Number(value).toFixed(3) },
    { title: '路由', dataIndex: 'routing_decision', width: 170, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    {
      title: '操作',
      width: 95,
      render: (_, row) => (
        <Button size="small" danger icon={<Trash2 size={14} />} onClick={(event) => { event.stopPropagation(); deleteInferenceResult(row) }}>
          删除
        </Button>
      )
    }
  ]

  const inferenceJobColumns: ColumnsType<InferenceJob> = [
    { title: '任务', dataIndex: 'inference_job_id', width: 150, render: shortId },
    { title: '模型', dataIndex: 'model_version_id', ellipsis: true, render: modelLabel },
    { title: '状态', dataIndex: 'status', width: 120, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    { title: '总数', dataIndex: 'total', width: 80 },
    { title: '成功', dataIndex: 'succeeded', width: 80 },
    { title: '失败', dataIndex: 'failed', width: 80 },
    {
      title: '操作',
      width: 95,
      render: (_, row) => (
        <Button size="small" danger icon={<Trash2 size={14} />} onClick={(event) => { event.stopPropagation(); deleteInferenceJob(row) }}>
          删除
        </Button>
      )
    }
  ]

  const reviewColumns: ColumnsType<ReviewTask> = [
    { title: '任务', dataIndex: 'review_task_id', width: 160, render: shortId },
    {
      title: '关联图片',
      width: 180,
      render: (_, row) => inferenceResultForReview(row)?.image_uri.split('/').pop() || shortId(row.inference_result_id)
    },
    {
      title: '预测类别',
      width: 110,
      render: (_, row) => <Tag>{predictedLabel(inferenceResultForReview(row))}</Tag>
    },
    {
      title: '质检判定',
      width: 110,
      render: (_, row) => {
        const result = inferenceResultForReview(row)
        return result ? <Tag color={tagColor(result.decision)}>{result.decision}</Tag> : '-'
      }
    },
    {
      title: '风险',
      width: 90,
      render: (_, row) => {
        const result = inferenceResultForReview(row)
        return result ? Number(result.risk_score).toFixed(3) : '-'
      }
    },
    { title: '原因', dataIndex: 'reason', ellipsis: true },
    { title: '优先级', dataIndex: 'priority', width: 90 },
    { title: '状态', dataIndex: 'status', width: 110, render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
    {
      title: '操作',
      width: 95,
      render: (_, row) => (
        <Button size="small" danger icon={<Trash2 size={14} />} onClick={(event) => { event.stopPropagation(); deleteReviewTask(row) }}>
          删除
        </Button>
      )
    }
  ]

  const llmColumns: ColumnsType<LLMConfig> = [
    { title: '配置', dataIndex: 'name', width: 150 },
    { title: '供应商', dataIndex: 'provider', width: 90, render: (value) => <Tag>{value}</Tag> },
    { title: '模型', dataIndex: 'model_name', ellipsis: true },
    {
      title: '接入智能体',
      width: 180,
      render: (_, row) => {
        const directlyBound = agentSettings.filter((setting) => setting.provider_config_id === row.config_id)
        const defaultBound = agentStatuses.filter((status) => status.status === 'default_ready' && status.provider_config_id === row.config_id)
        return directlyBound.length || defaultBound.length ? (
          <Space size={4} wrap>
            {directlyBound.length > 0 && (
              <Tooltip title={directlyBound.map((setting) => setting.display_name).join('、')}>
                <Tag color="green">直连 {directlyBound.length} 个</Tag>
              </Tooltip>
            )}
            {defaultBound.length > 0 && (
              <Tooltip title={`未单独配置、运行时使用本默认 API：${defaultBound.map((status) => status.display_name).join('、')}`}>
                <Tag color="blue">默认接入 {defaultBound.length} 个</Tag>
              </Tooltip>
            )}
          </Space>
        ) : (
          <Tag>未接入</Tag>
        )
      }
    },
    {
      title: '额度',
      width: 170,
      render: (_, row) => (
        <div className="quota-cell">
          <Progress percent={Math.round(row.quota_percent * 100)} size="small" status={row.quota_percent >= 0.9 ? 'exception' : 'active'} />
          <small>
            已用 {row.used_budget_cny} / {row.monthly_budget_cny || '不限'} 元
          </small>
        </div>
      )
    },
    {
      title: '状态',
      width: 120,
      render: (_, row) => (
        <Space size={4} wrap>
          <Tag color={row.enabled ? 'green' : 'default'}>{row.enabled ? '启用' : '停用'}</Tag>
          {row.is_default && <Tag color="blue">默认</Tag>}
          <Tag color={row.key_status === 'ready' ? 'green' : 'orange'}>
            {row.key_status === 'ready' ? '密钥已加密' : '需要录入密钥'}
          </Tag>
        </Space>
      )
    },
    {
      title: '操作',
      width: 280,
      render: (_, row) => (
        <Space size={6} onClick={(event) => event.stopPropagation()}>
          <Button size="small" onClick={() => openLlmConfigEditor(row)}>
            编辑
          </Button>
          <Button size="small" icon={<Brain size={14} />} onClick={() => openAgentSettingForConfig(row)}>
            智能体
          </Button>
          <Button size="small" onClick={() => testLlmConfig(row)}>
            测试
          </Button>
          <Button size="small" danger icon={<Trash2 size={14} />} onClick={() => deleteLlmConfig(row)}>
            删除
          </Button>
        </Space>
      )
    }
  ]

  const agentSettingColumns: ColumnsType<AgentSetting> = [
    { title: '智能体', dataIndex: 'display_name', width: 220 },
    { title: '职责', dataIndex: 'description', ellipsis: true },
    {
      title: '运行状态',
      width: 140,
      render: (_, row) => {
        const status = agentStatuses.find((item) => item.agent_key === row.agent_key)
        return (
          <Tooltip title={status?.message ?? row.description}>
            <Tag color={agentStatusColor(status?.status ?? (row.enabled ? 'ready' : 'disabled'))}>
              {agentStatusText(status?.status ?? 'ready')}
            </Tag>
          </Tooltip>
        )
      }
    },
    {
      title: '运行方式',
      width: 150,
      render: (_, row) => {
        if (row.runtime_type === 'local_fastapi') return '本地 FastAPI'
        if (row.runtime_type === 'local_model') return '本地模型'
        return '模型 API'
      }
    },
    {
      title: '模型配置',
      dataIndex: 'provider_name',
      width: 250,
      render: (value, row) => {
        const status = agentStatuses.find((item) => item.agent_key === row.agent_key)
        if (status?.status === 'default_ready') {
          return <Tooltip title={status.message}><Tag color="blue">默认 API · {status.provider_name}</Tag></Tooltip>
        }
        return value || <Tag>未单独配置</Tag>
      }
    },
    {
      title: '操作',
      width: 90,
      render: (_, row) => (
        <Button
          size="small"
          onClick={(event) => {
            event.stopPropagation()
            openAgentSetting(row)
          }}
        >
          配置
        </Button>
      )
    }
  ]

  const agentToolColumns: ColumnsType<AgentToolSpec> = [
    { title: '工具', dataIndex: 'display_name', width: 180 },
    { title: '调用名', dataIndex: 'name', width: 220, ellipsis: true },
    { title: '类别', dataIndex: 'category', width: 110, render: (value) => <Tag>{value}</Tag> },
    { title: '说明', dataIndex: 'description', ellipsis: true },
    {
      title: '风险',
      dataIndex: 'risk_level',
      width: 90,
      render: (value) => <Tag color={value === 'high' ? 'red' : value === 'medium' ? 'orange' : 'green'}>{value}</Tag>
    },
    {
      title: '执行约束',
      width: 220,
      render: (_, row) => (
        <Space size={4} wrap>
          {row.requires_project && <Tag color="blue">需要项目</Tag>}
          {row.requires_human_confirmation && <Tag color="orange">需确认</Tag>}
          {row.starts_long_running_task && <Tag color="purple">长任务</Tag>}
          {row.mcp_ready && <Tag color="cyan">可编排</Tag>}
        </Space>
      )
    },
    { title: '接口', dataIndex: 'endpoint', width: 260, ellipsis: true }
  ]

  const planRecordColumns: ColumnsType<GeneratedPlan> = [
    { title: '生成时间', dataIndex: 'created_at', width: 180, render: formatDateTime },
    {
      title: '类型',
      dataIndex: 'plan_type',
      width: 140,
      render: (value) => {
        if (value === 'big_model_finetune') return '大模型微调'
        if (value === 'dataset_config') return '数据集配置'
        return '小模型训练'
      }
    },
    { title: '方案', dataIndex: 'title', width: 260, ellipsis: true },
    { title: '摘要', dataIndex: 'summary', ellipsis: true },
    { title: '生成状态', dataIndex: 'source', width: 188, render: (value) => <PlanSourceStatus source={value} /> },
    {
      title: '操作',
      width: 210,
      render: (_, row) => (
        <Space size={6}>
          <Button
            size="small"
            type="primary"
            onClick={(event) => {
              event.stopPropagation()
              usePlanRecord(row)
            }}
          >
            使用
          </Button>
          <Button
            size="small"
            onClick={(event) => {
              event.stopPropagation()
              setDetail({ title: row.title, content: <JsonBlock value={row.payload} /> })
            }}
          >
            详情
          </Button>
          <Button
            size="small"
            danger
            icon={<Trash2 size={14} />}
            onClick={(event) => {
              event.stopPropagation()
              deletePlanRecord(row)
            }}
          >
            删除
          </Button>
        </Space>
      )
    }
  ]

  const primaryActions = (
    <Space wrap>
      {activeTab === 'dataset' && (
        <>
          <Button icon={<FolderPlus size={16} />} type="primary" onClick={() => setAction('dataset')}>
            提交并检查数据集
          </Button>
          <Button icon={<ClipboardCheck size={16} />} onClick={() => validateDataset()} disabled={!latestDataset}>
            重新检查最新版本
          </Button>
        </>
      )}
      {activeTab === 'training' && (
        <>
          <Button icon={<Brain size={16} />} type="primary" onClick={() => setAction('trainingPlan')} disabled={!latestDatasetReady}>
            生成方案
          </Button>
          <Button icon={<Play size={16} />} onClick={startTrainingRun} disabled={!trainingPlan}>
            启动训练
          </Button>
          <Button icon={<MessageSquareText size={16} />} onClick={() => setAction('bigModelPlan')}>
            大模型方案
          </Button>
        </>
      )}
      {activeTab === 'models' && (
        <>
          <Button icon={<Upload size={16} />} onClick={() => setAction('importModel')}>
            导入模型
          </Button>
        </>
      )}
      {activeTab === 'inference' && (
        <>
          <Button icon={<Play size={16} />} type="primary" onClick={() => setAction('inference')} disabled={!candidateModels.length}>
            批量推理
          </Button>
          <Button icon={<ShieldCheck size={16} />} onClick={() => setAction('review')} disabled={!reviewTasks.length}>
            提交复审
          </Button>
        </>
      )}
      {activeTab === 'memory' && (
        <>
          <Button icon={<Database size={16} />} type="primary" onClick={() => setAction('memory')}>
            写入记忆
          </Button>
          <Button icon={<Search size={16} />} onClick={() => setAction('memorySearch')}>
            搜索记忆
          </Button>
          <Button icon={<FileText size={16} />} onClick={() => setAction('report')}>
            生成报告
          </Button>
        </>
      )}
      {activeTab === 'agent' && (
        <>
          <Button icon={<Bot size={16} />} onClick={() => setAction('agent')}>
            打开智能体
          </Button>
        </>
      )}
    </Space>
  )

  return (
    <AntApp>
      <Layout className="app-shell">
        <Layout.Sider width={300} className="project-rail">
          <div className="brand">
            <ShieldCheck size={20} aria-hidden="true" />
            <div>
              <strong>质检智能体平台</strong>
              <span>QUALITY OPERATIONS</span>
            </div>
          </div>
          <Button block type="primary" icon={<FolderPlus size={16} />} onClick={openProjectModal}>
            创建项目
          </Button>
          <div className="project-list">
            {projects.length ? (
              projects.map((project) => (
                <div
                  className={`project-item ${project.project_id === selectedProjectId ? 'active' : ''}`}
                  key={project.project_id}
                  role="button"
                  tabIndex={0}
                  onClick={() => setSelectedProjectId(project.project_id)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      setSelectedProjectId(project.project_id)
                    }
                  }}
                >
                  <div className="project-item-head">
                    <span>{project.name}</span>
                    <Tooltip title="删除项目">
                      <Button
                        size="small"
                        danger
                        icon={<Trash2 size={14} />}
                        onClick={(event) => {
                          event.stopPropagation()
                          deleteProject(project)
                        }}
                      />
                    </Tooltip>
                  </div>
                  <small>{project.object_type}</small>
                  <div className="project-labels">
                    <Tag>{taskTypeText(project.task_type)}</Tag>
                  </div>
                </div>
              ))
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无项目" />
            )}
          </div>
        </Layout.Sider>
        <Layout className="main-layout">
          <header className="topbar">
            <div>
              <div className="eyebrow">质量运营</div>
              <Typography.Title level={3}>{selectedProject?.name ?? '请选择项目'}</Typography.Title>
              <Typography.Text type="secondary">
                {selectedProject ? `${selectedProject.object_type} / ${taskTypeText(selectedProject.task_type)}` : '创建项目后开始质检闭环'}
              </Typography.Text>
            </div>
            <Space>
              <span className="system-pulse" role="status">
                <span aria-hidden="true" /> 在线
              </span>
              <Tooltip title="刷新全量数据">
                <Button icon={<RefreshCw size={16} />} onClick={refreshAll} loading={busy} />
              </Tooltip>
              {primaryActions}
            </Space>
          </header>

          <main className="workbench">
            {selectedProject ? (
              <>
                <Tabs
                  activeKey={activeTab}
                  onChange={setActiveTab}
                  items={[
                    {
                      key: 'overview',
                      label: (
                        <span className="tab-label">
                          <Gauge size={15} /> 概览
                        </span>
                      ),
                      children: (
                        <div className="overview-grid">
                          <section className="surface overview-card">
                            <div className="overview-section-head">
                              <div className="section-title">项目状态</div>
                              <span>实时概览</span>
                            </div>
                            <div className="overview-metrics">
                              {[
                                { label: '数据集', value: datasets.length, tab: 'dataset' },
                                { label: '模型版本', value: models.length, tab: 'models' },
                                { label: '推理任务', value: inferenceJobs.length, tab: 'inference' },
                                { label: '待复审', value: reviewTasks.filter((item) => item.status !== 'resolved').length, tab: 'inference', tone: 'warn' },
                                { label: '记忆条目', value: memories.length, tab: 'memory' },
                                { label: '报告', value: reports.length, tab: 'memory' }
                              ].map((metric) => (
                                <button className={`overview-metric ${metric.tone ?? ''}`} key={metric.label} onClick={() => setActiveTab(metric.tab)}>
                                  <span>{metric.label}</span>
                                  <strong>{metric.value}</strong>
                                </button>
                              ))}
                            </div>
                          </section>
                          <section className="surface overview-card">
                            <div className="overview-section-head">
                              <div className="section-title">数据集</div>
                              <Button type="link" size="small" onClick={() => setActiveTab('dataset')}>管理数据集</Button>
                            </div>
                            {datasets.length ? (
                              <button className="dataset-summary-card" onClick={() => openDatasetDetail(datasets[0])}>
                                <div className="dataset-summary-icon"><Database size={18} /></div>
                                <div className="dataset-summary-main">
                                  <strong>{datasets[0].name}</strong>
                                  <span>{String(datasets[0].source_uri).toLowerCase().endsWith('.zip') ? 'ZIP 上传' : '文件夹上传'} · {datasets[0].labels.length} 个类别</span>
                                </div>
                                <Tag color={tagColor(datasets[0].status)}>{datasets[0].status}</Tag>
                              </button>
                            ) : (
                              <div className="overview-empty"><Database size={22} /><span>尚未接入数据集</span><Button size="small" type="primary" onClick={() => setActiveTab('dataset')}>去接入</Button></div>
                            )}
                          </section>
                          <section className="surface overview-card">
                            <div className="section-title">最近训练任务</div>
                            {trainingRuns.length ? (
                              <div className="training-run-list">
                                {trainingRuns.slice(0, 5).map((run) => (
                                  <div className="training-run-card" key={run.training_run_id} onClick={() => openRecord('训练任务', run)}>
                                    <div className="training-run-main">
                                      <div className="training-run-head">
                                        <strong>{shortId(run.training_run_id)}</strong>
                                        <Tag color={tagColor(run.status)}>{run.status}</Tag>
                                      </div>
                                      {isTaskTerminal(run.status) ? (
                                        <div className={`task-status-summary ${run.status}`}>
                                          {run.status === 'succeeded' ? '训练完成' : run.status === 'failed' ? '训练失败' : run.status === 'cancelled' ? '已终止' : run.status}
                                        </div>
                                      ) : (
                                        <Progress percent={Math.round(Number(run.progress) * 100)} size="small" status="active" />
                                      )}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无训练任务" />
                            )}
                          </section>
                          <section className="surface overview-card">
                            <div className="overview-section-head">
                              <div className="section-title">待复审队列</div>
                              <Button type="link" size="small" onClick={() => setActiveTab('inference')}>查看全部</Button>
                            </div>
                            {reviewTasks.some((item) => item.status !== 'resolved') ? (
                              <div className="review-summary-list">
                                {reviewTasks.filter((item) => item.status !== 'resolved').slice(0, 3).map((task) => {
                                  const result = inferenceResultForReview(task)
                                  return (
                                    <button className="review-summary-item" key={task.review_task_id} onClick={() => openRecord('复审任务', task)}>
                                      <span className="review-priority">{task.priority || '普通'}</span>
                                      <span className="review-summary-main">
                                        <strong>{result ? predictedLabel(result) : shortId(task.inference_result_id)}</strong>
                                        <small>{task.reason || '需要人工确认'}</small>
                                      </span>
                                      {result && <Tag color={tagColor(result.decision)}>{result.decision}</Tag>}
                                    </button>
                                  )
                                })}
                              </div>
                            ) : (
                              <div className="overview-empty"><ClipboardCheck size={22} /><span>当前没有待复审任务</span></div>
                            )}
                          </section>
                        </div>
                      )
                    },
                    {
                      key: 'orchestration',
                      label: (
                        <span className="tab-label">
                          <Bot size={15} /> 智能体编排
                        </span>
                      ),
                      children: (
                        <div className="orchestration-workbench">
                          <section className="orchestration-hero">
                            <div>
                              <Tag color="blue">多智能体任务工作台</Tag>
                              <Typography.Title level={4} className="orchestration-title">
                                {activeOrchestrator?.display_name ?? '加载编排定义中…'}
                              </Typography.Title>
                              <Typography.Paragraph>{activeOrchestrator?.purpose}</Typography.Paragraph>
                            </div>
                            <div className="orchestration-hero-actions">
                              {orchestrators.map((orchestrator) => (
                                <Button
                                  key={orchestrator.orchestrator_key}
                                  type={activeOrchestrator?.orchestrator_key === orchestrator.orchestrator_key ? 'primary' : 'default'}
                                  onClick={() => setActiveOrchestratorKey(orchestrator.orchestrator_key)}
                                >
                                  {orchestrator.display_name}
                                </Button>
                              ))}
                              {activeOrchestrator && (
                                <Button type="primary" icon={<Play size={16} />} loading={busy} onClick={() => startOrchestration(activeOrchestrator)}>
                                  发起本次编排
                                </Button>
                              )}
                            </div>
                          </section>

                          <section className="surface orchestration-canvas">
                            <div className="section-title section-title-row">
                              <span>协作链路</span>
                              <span className="orchestration-caption">点击任一智能体可配置其模型、提示词及授权工具</span>
                            </div>
                            <div className="agent-flow-canvas">
                              {activeOrchestrator?.members.map((member, index) => {
                                const step = activeOrchestrationRun?.steps.find((item) => item.agent_key === member.agent_key)
                                return (
                                  <div className="agent-flow-node-wrap" key={member.agent_key}>
                                    <button
                                      className={`agent-flow-node ${step?.status ?? 'ready'}`}
                                      onClick={() => {
                                        const setting = agentSettings.find((item) => item.agent_key === member.agent_key)
                                        if (setting) openAgentSetting(setting)
                                        else setDetail({ title: member.display_name, content: <JsonBlock value={member} /> })
                                      }}
                                    >
                                      <span className="agent-flow-number">{member.sequence}</span>
                                      <strong>{member.display_name}</strong>
                                      <small>{step?.status ?? 'ready'}</small>
                                      <div className="agent-flow-tools">
                                        {member.tool_bindings.map((binding) => (
                                          <Tag color={binding.requires_human_confirmation ? 'orange' : 'blue'} key={binding.tool_name}>
                                            {binding.tool_name}
                                          </Tag>
                                        ))}
                                      </div>
                                    </button>
                                    {index < (activeOrchestrator.members.length - 1) && <div className="agent-flow-arrow">→</div>}
                                  </div>
                                )
                              })}
                            </div>
                          </section>

                          <div className="orchestration-detail-grid">
                            <section className="surface">
                              <div className="section-title">本次协作运行</div>
                              {activeOrchestrationRun ? (
                                <>
                                  <Space wrap>
                                    <Tag color={activeOrchestrationRun.status === 'succeeded' ? 'green' : activeOrchestrationRun.status === 'waiting_approval' ? 'orange' : 'blue'}>
                                      {activeOrchestrationRun.status}
                                    </Tag>
                                    <strong>{activeOrchestrationRun.title}</strong>
                                  </Space>
                                  <p className="orchestration-result-message">{String(activeOrchestrationRun.final_result.message ?? '正在等待智能体返回结果。')}</p>
                                  <div className="orchestration-step-list">
                                    {activeOrchestrationRun.steps.map((step) => (
                                      <div className="orchestration-step" key={step.step_id}>
                                        <Tag color={step.status === 'succeeded' ? 'green' : step.status === 'waiting_approval' ? 'orange' : step.status === 'rejected' ? 'red' : 'default'}>{step.status}</Tag>
                                        <strong>{step.sequence}. {step.display_name}</strong>
                                        <span>{step.tool_names.join('、')}</span>
                                      </div>
                                    ))}
                                  </div>
                                </>
                              ) : (
                                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未发起该编排；从上方开始一次协作任务。" />
                              )}
                            </section>
                            <section className="surface orchestration-side-panel">
                              <div className="section-title">审批与协作历史</div>
                              {activeOrchestrationRun?.approvals.filter((item) => item.status === 'pending').map((approval) => (
                                <div className="orchestration-approval" key={approval.approval_request_id}>
                                  <ShieldCheck size={16} />
                                  <span>{approval.tool_name} 需要人工确认</span>
                                  <Button size="small" type="primary" onClick={() => decideOrchestrationApproval(approval.approval_request_id, true)}>批准</Button>
                                  <Button size="small" danger onClick={() => decideOrchestrationApproval(approval.approval_request_id, false)}>拒绝</Button>
                                </div>
                              ))}
                              <List
                                size="small"
                                dataSource={orchestrationRuns.filter((item) => item.orchestrator_key === activeOrchestrator?.orchestrator_key).slice(0, 5)}
                                locale={{ emptyText: '暂无协作历史' }}
                                renderItem={(run) => (
                                  <List.Item actions={[<Button type="link" size="small" onClick={() => setSelectedOrchestrationRun(run)}>查看</Button>]}>
                                    <Space size={6}>
                                      <Tag color={run.status === 'succeeded' ? 'green' : run.status === 'waiting_approval' ? 'orange' : 'blue'}>{run.status}</Tag>
                                      <span>{run.title}</span>
                                    </Space>
                                  </List.Item>
                                )}
                              />
                            </section>
                          </div>
                        </div>
                      )
                    },
                    {
                      key: 'dataset',
                      label: (
                        <span className="tab-label">
                          <Database size={15} /> 数据集
                        </span>
                      ),
                      children: (
                        <section className="surface">
                          <div className="dataset-guide">
                            <div>
                              <strong>辅助数据集接入</strong>
                              <span>上传文件夹或 ZIP 后，系统先用固定规则识别分类、检测、分割或异常检测结构。</span>
                            </div>
                            <ul>
                              <li>自动分析目录、图片和标注文件，不需要预先配置模式。</li>
                              <li>存在歧义时会给出最多三项可解释的接入方案。</li>
                              <li>确认建议后才会登记为可训练数据集。</li>
                            </ul>
                          </div>
                          <BulkDeleteBar scope="datasets" label="数据集" endpoint={(key) => `/api/v1/datasets/${key}`} />
                          <Table
                            rowKey="dataset_version_id"
                            size="middle"
                            dataSource={datasets}
                            columns={datasetColumns}
                            rowSelection={rowSelection('datasets')}
                            onRow={(row) => ({ onClick: () => openDatasetDetail(row) })}
                          />
                          <div className="dataset-processing-panel">
                            <div>
                              <strong>数据处理工作台</strong>
                              <span>先生成配置方案，再按需要执行划分、增强或查看生成模型预留入口。</span>
                            </div>
                            <Space wrap>
                              <Button icon={<Sparkles size={15} />} onClick={generateDatasetConfigPlan} disabled={!latestDataset} loading={busy}>
                                生成配置方案
                              </Button>
                              <Button icon={<Layers size={15} />} onClick={processDataset} disabled={!latestDataset} loading={busy}>
                                划分训练/验证/尾部数据
                              </Button>
                              <Button icon={<FlaskConical size={15} />} onClick={augmentDataset} disabled={!latestDataset} loading={busy}>
                                执行轻量增强
                              </Button>
                              <Button icon={<Sparkles size={15} />} onClick={openGenerationPlaceholder} disabled={!latestDataset} loading={busy}>
                                查看生成模型预留
                              </Button>
                            </Space>
                          </div>
                          {(datasetConfigPlan || datasetProcessResult || datasetAugmentResult) && (
                            <div className="dataset-result-grid">
                              {datasetConfigPlan && (
                                <button className="dataset-result-card" onClick={() => setDetail({ title: '数据集配置方案', content: <DatasetConfigPlanDetail plan={datasetConfigPlan} /> })}>
                                  <span>配置方案</span>
                                  <strong><PlanSourceStatus source={datasetConfigPlan.source} /></strong>
                                </button>
                              )}
                              {datasetProcessResult && (
                                <button className="dataset-result-card" onClick={() => setDetail({ title: '数据集处理结果', content: <DatasetProcessDetail result={datasetProcessResult} /> })}>
                                  <span>划分结果</span>
                                  <strong>train {datasetProcessResult.train_count} / val {datasetProcessResult.val_count}</strong>
                                </button>
                              )}
                              {datasetAugmentResult && (
                                <button className="dataset-result-card" onClick={() => setDetail({ title: '数据增强结果', content: <DatasetAugmentDetail result={datasetAugmentResult} /> })}>
                                  <span>增强结果</span>
                                  <strong>{datasetAugmentResult.generated_count} 张</strong>
                                </button>
                              )}
                            </div>
                          )}
                          {datasetReport && (
                            <div className="side-note">
                              <ClipboardCheck size={16} />
                              最近体检：{datasetReport.total_images} 张图，{Object.keys(datasetReport.class_distribution).length} 个类别
                            </div>
                          )}
                          {datasetProfile && (
                            <div className="distribution-panel">
                              <div className="distribution-title">
                                <span>
                                  <Gauge size={16} />
                                  类别分布
                                </span>
                                <small>
                                  样本 {datasetProfile.dataset_size}，类别 {datasetProfile.num_classes}
                                </small>
                              </div>
                              <ClassDistribution distribution={datasetProfile.class_distribution} />
                            </div>
                          )}
                        </section>
                      )
                    },
                    {
                      key: 'training',
                      label: (
                        <span className="tab-label">
                          <Brain size={15} /> 训练模型
                        </span>
                      ),
                      children: (
                        <div className="training-grid">
                          <section className="surface training-wide">
                            <div className="section-title">训练输入闭环</div>
                            <div className="loop-grid">
                              <div className="loop-card">
                                <span>当前数据集</span>
                                <strong>{latestDataset ? `${latestDataset.name} / ${taskTypeText(latestDataset.task_type)}` : '未配置'}</strong>
                                <small>{latestDatasetReady ? '已通过体检，可生成训练方案' : '需要先提交并通过数据体检'}</small>
                              </div>
                              <div className="loop-card">
                                <span>数据配置方案</span>
                                <strong>{datasetConfigPlan ? <PlanSourceStatus source={datasetConfigPlan.source} /> : '未生成'}</strong>
                                <small>用于划分 train/val/holdout 与 head/middle/tail</small>
                              </div>
                              <div className="loop-card">
                                <span>已注册小模型</span>
                                <strong>{candidateModels.length}</strong>
                                <small>候选 / staging / champion 均可进入推理选择</small>
                              </div>
                            </div>
                            <Table
                              rowKey="dataset_version_id"
                              size="small"
                              dataSource={datasets}
                              columns={datasetColumns}
                              tableLayout="fixed"
                              scroll={{ x: 780 }}
                              locale={{ emptyText: '暂无数据集，请先在数据集页提交并检查' }}
                              onRow={(row) => ({ onClick: () => openDatasetDetail(row) })}
                            />
                          </section>
                          {trainingPlan && (
                            <section className="surface">
                              <div className="section-title">小模型训练方案</div>
                              <Descriptions bordered size="small" column={{ xs: 1, sm: 2, md: 4 }}>
                                <Descriptions.Item label="推荐模型">{trainingPlan.recommended_models.map((item) => item.name).join('，')}</Descriptions.Item>
                                <Descriptions.Item label="任务类型">{taskTypeText(trainingPlan.task_type)}</Descriptions.Item>
                                <Descriptions.Item label="评估指标">{trainingPlan.evaluation_metrics.join('，')}</Descriptions.Item>
                                <Descriptions.Item label="操作">
                                  <Button size="small" type="primary" icon={<Play size={14} />} onClick={startTrainingRun}>
                                    评估并启动训练
                                  </Button>
                                </Descriptions.Item>
                              </Descriptions>
                            </section>
                          )}
                          {bigModelPlan && (
                            <section className="surface">
                              <div className="section-title">大模型方案与微调实验包</div>
                              <div className="form-note">
                                大模型微调已降级为高级实验能力。主流程建议使用小模型训练 + 大模型 API/本地推理复审；这里默认只生成模型下载任务、SFT 数据包和可审阅命令。
                              </div>
                              <Descriptions bordered size="small" column={{ xs: 1, sm: 2, md: 4 }}>
                                <Descriptions.Item label="推荐模型">{bigModelPlan.recommended_model}</Descriptions.Item>
                                <Descriptions.Item label="备选模型" span={2}>
                                  <Space wrap size={[6, 6]}>
                                    {bigModelPlan.backup_models.length > 0
                                      ? bigModelPlan.backup_models.map((item) => <Tag key={item}>{item}</Tag>)
                                      : <Typography.Text type="secondary">暂无备选模型</Typography.Text>}
                                  </Space>
                                </Descriptions.Item>
                                <Descriptions.Item label="微调方式">{bigModelPlan.method}</Descriptions.Item>
                                <Descriptions.Item label="预计显存">{bigModelPlan.estimated_vram_gb} GB</Descriptions.Item>
                                <Descriptions.Item label="操作">
                                  <Space wrap>
                                    <Button size="small" type="primary" icon={<Upload size={14} />} onClick={() => createModelAssetTask('download')}>
                                      评估并下载
                                    </Button>
                                    <Button size="small" icon={<FileText size={14} />} onClick={prepareBigModelFineTunePackage}>
                                      生成实验包
                                    </Button>
                                  </Space>
                                </Descriptions.Item>
                              </Descriptions>
                              <div className="advanced-finetune">
                                <div>
                                  <strong>高级实验执行</strong>
                                  <small>真实微调依赖 ms-swift、CUDA、模型模板和数据格式，默认不作为生产主链路。</small>
                                </div>
                                <Switch checked={advancedFineTuneOpen} onChange={setAdvancedFineTuneOpen} />
                              </div>
                              {advancedFineTuneOpen && (
                                <div className="form-note advanced-warning">
                                  开启后才允许直接提交真实微调任务。建议先生成实验包并审阅 README 与 run_swift_sft.sh；换模型时需要确认 model_type/template/data 格式均匹配当前 ms-swift 版本。
                                  <div style={{ marginTop: 8 }}>
                                    <Button size="small" danger icon={<Play size={14} />} onClick={() => createModelAssetTask('finetune')}>
                                      我已确认环境与数据，启动实验微调
                                    </Button>
                                  </div>
                                </div>
                              )}
                            </section>
                          )}
                          <section className="surface">
                            <div className="section-title">方案记录</div>
                            <BulkDeleteBar scope="planRecords" label="方案记录" endpoint={(key) => `/api/v1/training/plan-records/${key}`} />
                            <Table
                              rowKey="plan_id"
                              size="middle"
                              dataSource={planRecords}
                              columns={planRecordColumns}
                              rowSelection={rowSelection('planRecords')}
                              tableLayout="fixed"
                              scroll={{ x: 900 }}
                              locale={{ emptyText: '暂无方案记录，生成训练方案或大模型方案后会自动保存' }}
                              onRow={(row) => ({ onClick: () => setDetail({ title: row.title, content: <JsonBlock value={row.payload} /> }) })}
                            />
                          </section>
                          <section className="surface">
                            <div className="section-title">模型下载/微调任务</div>
                            {modelAssetTasks.length > 0 ? (
                              <>
                                <CardBulkDeleteBar
                                  scope="modelAssetTasks"
                                  label="模型资产任务"
                                  keys={modelAssetTasks.map((task) => task.task_id)}
                                  endpoint={(key) => `/api/v1/training/model-tasks/${key}`}
                                />
                                <div className="training-run-list">
                                  {modelAssetTasks.map((task) => (
                                    <div className="training-run-card" key={task.task_id} onClick={() => openRecord('模型任务', task)}>
                                      <div className="training-run-main">
                                        <div className="training-run-head">
                                          <Checkbox
                                            checked={isSelected('modelAssetTasks', task.task_id)}
                                            onClick={(event) => event.stopPropagation()}
                                            onChange={(event) => toggleSelection('modelAssetTasks', task.task_id, event.target.checked)}
                                          />
                                          <strong>{task.task_type === 'download' ? '模型下载' : '大模型微调'} / {shortId(task.task_id)}</strong>
                                          <Tag color={tagColor(task.status)}>{task.status}</Tag>
                                        </div>
                                        {isTaskTerminal(task.status) ? (
                                          <div className={`task-status-summary ${task.status}`}>
                                            {task.status === 'succeeded' ? '已完成' : task.status === 'failed' ? '执行失败' : task.status === 'cancelled' ? '已取消' : task.status}
                                          </div>
                                        ) : (
                                          <Progress percent={Math.round(Number(task.progress) * 100)} size="small" status="active" />
                                        )}
                                        <div className="training-run-meta">
                                          <span>目标目录：{task.target_dir || '-'}</span>
                                        </div>
                                        {task.status === 'running' && task.logs.length > 0 && (
                                          <div className="training-run-hint">{task.logs[task.logs.length - 1]}</div>
                                        )}
                                        {task.error_message && <div className="training-run-error">{trainingErrorText(task.error_message)}</div>}
                                      </div>
                                      <div className="training-run-actions" onClick={(event) => event.stopPropagation()}>
                                        {task.status === 'running' && (
                                          <Button size="small" icon={<Pause size={14} />} onClick={() => pauseModelAssetTask(task)}>
                                            暂停
                                          </Button>
                                        )}
                                        {['paused', 'failed', 'waiting_execution'].includes(task.status) && (
                                          <Button size="small" type="primary" icon={<Play size={14} />} onClick={() => resumeModelAssetTask(task)}>
                                            继续
                                          </Button>
                                        )}
                                        <Button size="small" danger icon={<Trash2 size={14} />} onClick={() => deleteModelAssetTask(task)}>
                                          删除
                                        </Button>
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              </>
                            ) : (
                              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无模型下载或微调任务" />
                            )}
                          </section>
                          <section className="surface">
                            <div className="section-title">训练任务</div>
                            {trainingRuns.length ? (
                              <div className="training-run-list">
                                <CardBulkDeleteBar
                                  scope="trainingRuns"
                                  label="训练任务"
                                  keys={trainingRuns.map((run) => run.training_run_id)}
                                  endpoint={(key) => `/api/v1/training/runs/${key}`}
                                />
                                {trainingRuns.map((run) => (
                                  <div className="training-run-card" key={run.training_run_id} onClick={() => openRecord('训练任务', run)}>
                                    <div className="training-run-main">
                                      <div className="training-run-head">
                                        <Checkbox
                                          checked={isSelected('trainingRuns', run.training_run_id)}
                                          onClick={(event) => event.stopPropagation()}
                                          onChange={(event) => toggleSelection('trainingRuns', run.training_run_id, event.target.checked)}
                                        />
                                        <strong>{shortId(run.training_run_id)}</strong>
                                        <Tag color={tagColor(run.status)}>{run.status}</Tag>
                                      </div>
                                      {isTaskTerminal(run.status) ? (
                                        <div className={`task-status-summary ${run.status}`}>
                                          {run.status === 'succeeded' ? '训练完成' : run.status === 'failed' ? '训练失败' : run.status === 'cancelled' ? '已终止' : run.status}
                                        </div>
                                      ) : (
                                        <Progress percent={Math.round(Number(run.progress) * 100)} size="small" status="active" />
                                      )}
                                      {isTrainingActive(run.status) && run.logs.length > 0 && (
                                        <div className="training-run-hint">{run.logs[run.logs.length - 1]}</div>
                                      )}
                                      {run.error_message && <div className="training-run-error">{trainingErrorText(run.error_message)}</div>}
                                      <div className="training-run-meta">
                                        <span>准确率：{metricPercent(run.metrics, ['accuracy', 'map50', 'map50_95', 'auroc'])}</span>
                                        <span>召回率：{metricPercent(run.metrics, ['defect_recall', 'recall', 'macro_recall'])}</span>
                                        <span>模型：{shortId(run.model_version_id)}</span>
                                      </div>
                                    </div>
                                    <div className="training-run-actions" onClick={(event) => event.stopPropagation()}>
                                      {isTrainingActive(run.status) ? (
                                        <Button
                                          size="small"
                                          danger
                                          onClick={(event) => {
                                            event.stopPropagation()
                                            cancelTrainingRun(run)
                                          }}
                                        >
                                          终止
                                        </Button>
                                      ) : (
                                        <Button
                                          size="small"
                                          danger
                                          icon={<Trash2 size={14} />}
                                          onClick={(event) => {
                                            event.stopPropagation()
                                            deleteTrainingRun(run)
                                          }}
                                        >
                                          删除
                                        </Button>
                                      )}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无训练任务" />
                            )}
                          </section>
                        </div>
                      )
                    },
                    {
                      key: 'models',
                      label: (
                        <span className="tab-label">
                          <Layers size={15} /> 模型管理
                        </span>
                      ),
                      children: (
                        <div className="training-grid">
                          <section className="surface training-wide">
                            <div className="section-title">模型资产概览</div>
                            <div className="loop-grid">
                              <div className="loop-card">
                                <span>默认推理小模型</span>
                                <strong>{championModel ? modelLabel(championModel.model_version_id) : '未注册'}</strong>
                                <small>来自训练完成后的模型注册表</small>
                              </div>
                              <div className="loop-card">
                                <span>候选小模型</span>
                                <strong>{candidateModels.length}</strong>
                                <small>candidate / staging / champion 均可用于推理选择</small>
                              </div>
                              <div className="loop-card">
                                <span>已下载大模型</span>
                                <strong>{downloadedBigModels.length}</strong>
                                <small>{downloadedBigModels[0]?.target_dir || '用于视觉专家复审、报告和问答'}</small>
                              </div>
                              <div className="loop-card">
                                <span>微调大模型权重</span>
                                <strong>{fineTunedBigModels.length}</strong>
                                <small>{fineTunedBigModels[0]?.target_dir || '完成后可绑定到智能体本地模型配置'}</small>
                              </div>
                            </div>
                          </section>
                          <section className="surface">
                            <div className="section-title">模型注册表</div>
                            <BulkDeleteBar scope="models" label="模型版本" endpoint={(key) => `/api/v1/models/${key}`} />
                            <Table
                              rowKey="model_version_id"
                              size="middle"
                              dataSource={models}
                              tableLayout="fixed"
                              scroll={{ x: 760 }}
                              columns={modelColumns}
                              rowSelection={rowSelection('models')}
                              locale={{ emptyText: '暂无模型版本，可从训练完成后注册或手动导入模型' }}
                              onRow={(row) => ({ onClick: () => openRecord('模型版本', row) })}
                            />
                          </section>
                          <section className="surface">
                            <div className="section-title">可用大模型资产</div>
                            {[...downloadedBigModels, ...fineTunedBigModels].length > 0 ? (
                              <div className="asset-readonly-grid">
                                {[...downloadedBigModels, ...fineTunedBigModels].map((task) => (
                                  <button key={task.task_id} className="asset-readonly-card" onClick={() => openRecord('可用模型资产', task)}>
                                    <span>{task.task_type === 'download' ? '已下载权重' : '微调权重'}</span>
                                    <strong>{task.target_dir.split('/').pop() || shortId(task.task_id)}</strong>
                                    <small>{task.target_dir}</small>
                                  </button>
                                ))}
                              </div>
                            ) : (
                              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无可用大模型资产，下载或微调完成后会显示在这里" />
                            )}
                          </section>
                        </div>
                      )
                    },
                    {
                      key: 'inference',
                      label: (
                        <span className="tab-label">
                          <FlaskConical size={15} /> 推理复审
                        </span>
                      ),
                      children: (
                        <div className="training-grid">
                          <section className="surface training-wide">
                            <div className="section-title">推理任务追溯</div>
                            <BulkDeleteBar scope="inferenceJobs" label="推理任务" endpoint={(key) => `/api/v1/inference/jobs/${key}`} />
                            <Table
                              rowKey="inference_job_id"
                              size="small"
                              dataSource={inferenceJobs}
                              columns={inferenceJobColumns}
                              tableLayout="fixed"
                              scroll={{ x: 840 }}
                              rowSelection={rowSelection('inferenceJobs')}
                              locale={{ emptyText: '暂无推理任务' }}
                              onRow={(row) => ({ onClick: () => openRecord('推理任务', row) })}
                            />
                          </section>
                          <div className="split">
                            <section className="surface">
                              <div className="section-title">推理结果</div>
                              <BulkDeleteBar scope="inferenceResults" label="推理结果" endpoint={(key) => `/api/v1/inference/results/${key}`} />
                              <Table
                                rowKey="inference_result_id"
                                size="middle"
                                dataSource={inferenceResults}
                                columns={inferenceColumns}
                                tableLayout="fixed"
                                scroll={{ x: 860 }}
                                rowSelection={rowSelection('inferenceResults')}
                                onRow={(row) => ({ onClick: () => openRecord('推理结果', row) })}
                              />
                            </section>
                            <section className="surface narrow">
                              <div className="section-title">复审队列</div>
                              <BulkDeleteBar scope="reviewTasks" label="复审任务" endpoint={(key) => `/api/v1/review/tasks/${key}`} />
                              <Table
                                rowKey="review_task_id"
                                size="middle"
                                dataSource={reviewTasks}
                                columns={reviewColumns}
                                tableLayout="fixed"
                                scroll={{ x: 980 }}
                                rowSelection={rowSelection('reviewTasks')}
                                onRow={(row) => ({ onClick: () => openRecord('复审任务', row) })}
                              />
                            </section>
                          </div>
                        </div>
                      )
                    },
                    {
                      key: 'memory',
                      label: (
                        <span className="tab-label">
                          <Layers size={15} /> 记忆报告
                        </span>
                      ),
                      children: (
                        <div className="split">
                          <section className="surface">
                            <div className="section-title">经验记忆</div>
                            <BulkDeleteBar scope="memories" label="经验记忆" endpoint={(key) => `/api/v1/memory/${key}`} />
                            <Table
                              rowKey="memory_id"
                              size="middle"
                              dataSource={memories}
                              rowSelection={rowSelection('memories')}
                              columns={[
                                { title: '类型', dataIndex: 'memory_type', width: 140 },
                                { title: '缺陷', dataIndex: 'defect_type', width: 120 },
                                { title: '内容', dataIndex: 'content', ellipsis: true },
                                { title: '确认', dataIndex: 'expert_verified', width: 90, render: (value) => (value ? <Badge status="success" text="是" /> : '否') },
                                {
                                  title: '操作',
                                  width: 95,
                                  render: (_, row) => (
                                    <Button size="small" danger icon={<Trash2 size={14} />} onClick={(event) => { event.stopPropagation(); deleteMemoryItem(row) }}>
                                      删除
                                    </Button>
                                  )
                                }
                              ]}
                              onRow={(row) => ({ onClick: () => openRecord('经验记忆', row) })}
                            />
                          </section>
                          <section className="surface narrow">
                            <div className="section-title">报告</div>
                            <BulkDeleteBar scope="reports" label="报告" endpoint={(key) => `/api/v1/reports/${key}`} />
                            <Table
                              rowKey="report_job_id"
                              size="middle"
                              dataSource={reports}
                              rowSelection={rowSelection('reports')}
                              columns={[
                                { title: '报告', dataIndex: 'report_job_id', render: shortId },
                                { title: '类型', dataIndex: 'report_type' },
                                { title: '状态', dataIndex: 'status', render: (value) => <Tag color={tagColor(value)}>{value}</Tag> },
                                {
                                  title: '操作',
                                  width: 95,
                                  render: (_, row) => (
                                    <Button size="small" danger icon={<Trash2 size={14} />} onClick={(event) => { event.stopPropagation(); deleteReportJob(row) }}>
                                      删除
                                    </Button>
                                  )
                                }
                              ]}
                              onRow={(row) => ({ onClick: () => setDetail({ title: '质量报告', content: <ReportDetail report={row} /> }) })}
                            />
                          </section>
                        </div>
                      )
                    },
                    {
                      key: 'agent',
                      label: (
                        <span className="tab-label">
                          <MessageSquareText size={15} /> 智能体
                        </span>
                      ),
                      children: (
                        <div className="agent-grid">
                          <section className="surface agent-smoke-test-panel">
                            <div className="section-title section-title-row">
                              <div>
                                <span>智能体冒烟测试</span>
                                <p className="section-help">默认仅检查配置、工具授权和编排 dry-run，不会创建训练、数据集或推理任务。</p>
                              </div>
                              <Space wrap>
                                <Button loading={busy} onClick={() => runAgentSmokeTest(false)}>安全检查</Button>
                                <Button type="primary" loading={busy} onClick={() => runAgentSmokeTest(true)}>验证真实模型</Button>
                              </Space>
                            </div>
                            {agentSmokeTest ? (
                              <>
                                <div className="smoke-test-summary" aria-label="冒烟测试汇总">
                                  <Tag color={agentSmokeTest.mode === 'external-model' ? 'blue' : 'default'}>{agentSmokeTest.mode === 'external-model' ? '含真实模型验证' : '安全 dry-run'}</Tag>
                                  <Tag color="green">通过 {agentSmokeTest.passed}</Tag>
                                  <Tag color="orange">需关注 {agentSmokeTest.warnings}</Tag>
                                  <Tag color="red">失败 {agentSmokeTest.failed}</Tag>
                                </div>
                                <div className="smoke-test-list">
                                  {agentSmokeTest.items.map((item) => (
                                    <article className="smoke-test-item" key={item.item_id}>
                                      <div className="smoke-test-item-head">
                                        <div>
                                          <Tag color={smokeTestColor(item.status)}>{smokeTestText(item.status)}</Tag>
                                          <strong>{item.title}</strong>
                                        </div>
                                        <span>{item.duration_ms ? `${item.duration_ms} ms` : item.scope === 'orchestration' ? 'dry-run' : '配置检查'}</span>
                                      </div>
                                      <p>{item.summary}</p>
                                      {item.runtime_source && <small>运行来源：{item.runtime_source}</small>}
                                      {item.details.filter(Boolean).length > 0 && <small>{item.details.filter(Boolean).join(' · ')}</small>}
                                    </article>
                                  ))}
                                </div>
                              </>
                            ) : (
                              <div className="smoke-test-empty">尚未执行测试。建议先运行“安全检查”，确认状态无误后再按需验证真实模型。</div>
                            )}
                          </section>
                          <section className="surface orchestration-wide">
                            <div className="section-title section-title-row">
                              <span>智能体编排中心</span>
                              <Tag color="blue">以业务闭环组织专业智能体与工具</Tag>
                            </div>
                            <div className="orchestrator-card-grid">
                              {orchestrators.map((orchestrator) => (
                                <article className="orchestrator-card" key={orchestrator.orchestrator_key}>
                                  <div className="orchestrator-card-heading">
                                    <div>
                                      <strong>{orchestrator.display_name}</strong>
                                      <p>{orchestrator.description}</p>
                                    </div>
                                    <Button type="primary" size="small" loading={busy} onClick={() => startOrchestration(orchestrator)}>
                                      发起编排
                                    </Button>
                                  </div>
                                  <div className="orchestrator-members">
                                    {orchestrator.members.map((member) => (
                                      <div className="orchestrator-member" key={member.agent_key}>
                                        <Badge status="processing" />
                                        <span>{member.sequence}. {member.display_name}</span>
                                        <div>
                                          {member.tool_bindings.map((binding) => (
                                            <Tag color={binding.requires_human_confirmation ? 'orange' : 'default'} key={binding.tool_name}>
                                              {binding.tool_name}
                                            </Tag>
                                          ))}
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                </article>
                              ))}
                            </div>
                            {selectedOrchestrationRun && (
                              <div className="orchestration-run-panel">
                                <div className="section-subtitle">当前编排：{selectedOrchestrationRun.title}</div>
                                <Space wrap>
                                  <Tag color={selectedOrchestrationRun.status === 'succeeded' ? 'green' : selectedOrchestrationRun.status === 'waiting_approval' ? 'orange' : 'blue'}>
                                    {selectedOrchestrationRun.status}
                                  </Tag>
                                  <span>{String(selectedOrchestrationRun.final_result.message ?? '')}</span>
                                </Space>
                                <div className="orchestration-step-list">
                                  {selectedOrchestrationRun.steps.map((step) => (
                                    <div className="orchestration-step" key={step.step_id}>
                                      <Tag color={step.status === 'succeeded' ? 'green' : step.status === 'waiting_approval' ? 'orange' : step.status === 'rejected' ? 'red' : 'default'}>
                                        {step.status}
                                      </Tag>
                                      <strong>{step.sequence}. {step.display_name}</strong>
                                      <span>{step.tool_names.join('、') || '无工具'}</span>
                                    </div>
                                  ))}
                                </div>
                                {selectedOrchestrationRun.approvals.filter((approval) => approval.status === 'pending').map((approval) => (
                                  <div className="orchestration-approval" key={approval.approval_request_id}>
                                    <ShieldCheck size={16} />
                                    <span>“{approval.tool_name}” 为 {approval.risk_level} 风险操作，需人工审批。</span>
                                    <Button size="small" type="primary" onClick={() => decideOrchestrationApproval(approval.approval_request_id, true)}>批准 dry-run</Button>
                                    <Button size="small" danger onClick={() => decideOrchestrationApproval(approval.approval_request_id, false)}>拒绝</Button>
                                  </div>
                                ))}
                              </div>
                            )}
                          </section>
                          <section className="surface">
                            <div className="section-title section-title-row">
                              <span>智能体与模型 API 配置</span>
                              <Button
                                size="small"
                                type="primary"
                                onClick={() => {
                                  llmConfigForm.resetFields()
                                  setEditingLlmConfig(undefined)
                                  setAction('llmConfig')
                                }}
                              >
                                添加 API 配置
                              </Button>
                            </div>
                            <div className="section-subtitle first">API 池与额度</div>
                            <BulkDeleteBar scope="llmConfigs" label="模型 API 配置" endpoint={(key) => `/api/v1/agents/llm-configs/${key}`} />
                            <Table
                              rowKey="config_id"
                              size="middle"
                              dataSource={llmConfigs}
                              columns={llmColumns}
                              tableLayout="fixed"
                              scroll={{ x: 980 }}
                              rowSelection={rowSelection('llmConfigs')}
                              locale={{ emptyText: '还没有配置模型 API，请先在 API 池中添加密钥' }}
                              onRow={(row) => ({ onClick: () => openRecord('模型 API 配置', row) })}
                            />
                            <div className="section-subtitle">系统必备智能体</div>
                            <Table
                              rowKey="agent_key"
                              size="middle"
                              dataSource={agentSettings}
                              columns={agentSettingColumns}
                              tableLayout="fixed"
                              scroll={{ x: 980 }}
                              locale={{ emptyText: '暂无智能体配置' }}
                              onRow={(row) => ({ onClick: () => openAgentSetting(row) })}
                            />
                            <div className="section-subtitle">智能体工具注册表</div>
                            <Table
                              rowKey="name"
                              size="middle"
                              dataSource={agentTools}
                              columns={agentToolColumns}
                              tableLayout="fixed"
                              scroll={{ x: 1200, y: 360 }}
                              locale={{ emptyText: '暂无工具注册信息' }}
                              onRow={(row) => ({
                                onClick: () => setDetail({ title: row.display_name, content: <JsonBlock value={row} /> })
                              })}
                            />
                          </section>
                          {agentRun && (
                            <section className="agent-stage agent-wide">
                              <div className="agent-answer">
                                <Bot size={22} />
                                <div>
                                  <strong>执行意图：{agentRun.parsed_intent}</strong>
                                  <p>{String(agentRun.final_result.reply ?? '已完成。')}</p>
                                </div>
                              </div>
                              <Descriptions bordered column={1} size="small">
                                <Descriptions.Item label="计划">{agentRun.plan.join(' / ')}</Descriptions.Item>
                                <Descriptions.Item label="工具">{agentRun.tool_calls.map((call) => call.tool_name).join(', ') || '-'}</Descriptions.Item>
                                <Descriptions.Item label="结果">
                                  <JsonBlock value={agentRun.final_result} />
                                </Descriptions.Item>
                              </Descriptions>
                            </section>
                          )}
                        </div>
                      )
                    }
                  ]}
                />
              </>
            ) : (
              <section className="empty-stage">
                <FolderPlus size={38} />
                <Typography.Title level={4}>还没有选择项目</Typography.Title>
                <Typography.Text type="secondary">先创建或选择一个质检项目，再进入数据、模型和复审闭环。</Typography.Text>
                <Button type="primary" icon={<FolderPlus size={16} />} onClick={openProjectModal}>
                  创建项目
                </Button>
              </section>
            )}
          </main>
        </Layout>
      </Layout>

      <Modal
        title="创建质检项目"
        open={projectModalOpen}
        onCancel={closeProjectModal}
        footer={null}
        width={780}
        destroyOnClose={false}
      >
        <Form
          form={projectForm}
          layout="vertical"
          initialValues={{ task_type: 'detection', object_type: '待检产品' }}
          onFinish={createProject}
        >
          <div className="modal-form-grid">
            <Form.Item name="name" label="项目名称" rules={[{ required: true, message: '请输入项目名称' }]}>
              <Input placeholder="例如：通用外观质检项目" />
            </Form.Item>
            <Form.Item name="task_type" label="任务类型">
              <Select options={taskTypes} />
            </Form.Item>
          </div>
          <Form.Item name="object_type" label="检测对象">
            <Input placeholder="例如：零部件、包装件、电子组件" />
          </Form.Item>
          <div className="modal-actions">
            <Button onClick={closeProjectModal}>取消</Button>
            <Button type="primary" htmlType="submit" loading={busy}>
              创建
            </Button>
          </div>
        </Form>
      </Modal>

      <Modal
        title="删除数据集版本"
        open={Boolean(datasetPendingDeletion)}
        okText="删除"
        okType="danger"
        cancelText="取消"
        confirmLoading={busy}
        onOk={confirmDatasetDeletion}
        onCancel={() => !busy && setDatasetPendingDeletion(undefined)}
      >
        <Typography.Paragraph>
          确认删除「{datasetPendingDeletion?.name}」及其上传缓存吗？
        </Typography.Paragraph>
        <Typography.Text type="secondary">
          若该数据集已关联训练方案或训练任务，系统会拒绝删除，并保留原有数据。
        </Typography.Text>
      </Modal>

      <Drawer
        title={action ? actionTitles[action] : ''}
        open={Boolean(action)}
        onClose={closeAction}
        width={580}
        destroyOnClose
      >
        {renderActionForm()}
      </Drawer>

      <Drawer title={detail?.title} open={Boolean(detail)} onClose={() => setDetail(undefined)} width={620}>
        {detail?.content}
      </Drawer>
    </AntApp>
  )

  function renderActionForm() {
    if (!selectedProject) return <Empty description="请先选择项目" />

    if (action === 'dataset') {
      return (
        <Form
          form={datasetForm}
          layout="vertical"
          initialValues={{ name: 'dataset-v1' }}
          onFinish={(values) => (datasetIntakeAnalysis ? confirmDatasetIntake(values) : createDataset(values))}
        >
          <div className="drawer-guide">
            <strong>辅助数据集接入</strong>
            <ul>
              <li>无需预先选择任务类型、标签模式或标注格式。</li>
              <li>上传后，系统先用固定规则识别目录结构和标注文件，不依赖外部 API。</li>
              <li>只有确认方案后，数据才会登记为正式数据集。</li>
            </ul>
          </div>
          <Form.Item name="name" label="版本名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <div className="dataset-uploader">
            <input
              ref={folderInputRef}
              type="file"
              multiple
              className="native-file-input"
              tabIndex={-1}
              aria-hidden="true"
              onClick={(event) => {
                event.currentTarget.value = ''
              }}
              onChange={(event) => selectDatasetFiles(event.target.files)}
              {...({ webkitdirectory: '', directory: '' } as Record<string, string>)}
            />
            <input
              ref={zipInputRef}
              type="file"
              accept=".zip"
              className="native-file-input"
              tabIndex={-1}
              aria-hidden="true"
              onClick={(event) => {
                event.currentTarget.value = ''
              }}
              onChange={(event) => selectDatasetFiles(event.target.files)}
            />
            <div>
              <strong>本地数据集</strong>
              <span>选择文件夹或 ZIP 后，系统用固定规则识别数据类型、标签和接入方式。</span>
            </div>
            <div className="dataset-upload-controls">
              <Button
                icon={<FolderPlus size={15} />}
                disabled={busy || !['idle', 'done'].includes(datasetUploadStatus)}
                onClick={() => folderInputRef.current?.click()}
              >
                选择文件夹
              </Button>
              <Button
                icon={<Upload size={15} />}
                disabled={busy || !['idle', 'done'].includes(datasetUploadStatus)}
                onClick={() => zipInputRef.current?.click()}
              >
                选择 ZIP
              </Button>
            </div>
            {datasetFiles.length ? (
              <div className="dataset-upload-summary">
                已选择 {datasetFiles.length} 个文件，约 {formatBytes(datasetFiles.reduce((total, file) => total + file.size, 0))}
              </div>
            ) : (
              <div className="dataset-upload-summary muted">尚未选择数据集。</div>
            )}
            {datasetUploadProgress !== null && (
              <div className="dataset-upload-progress">
                <div>
                  {datasetUploadStage || '正在上传数据集'}
                  {datasetFiles.length > 1 ? ` · 已完成 ${uploadedFileCount}/${datasetFiles.length}` : ''}
                </div>
                <Progress percent={datasetUploadProgress} size="small" status={datasetUploadProgress >= 100 ? 'success' : 'active'} />
                <Space size={8} wrap>
                  {datasetUploadStatus === 'uploading' && (
                    <Button size="small" icon={<Pause size={14} />} onClick={pauseDatasetUpload}>
                      暂停
                    </Button>
                  )}
                  {datasetUploadStatus === 'paused' && (
                    <Button size="small" type="primary" icon={<Play size={14} />} onClick={resumeDatasetUpload}>
                      继续
                    </Button>
                  )}
                  {['uploading', 'paused'].includes(datasetUploadStatus) && (
                    <Button size="small" danger icon={<Trash2 size={14} />} onClick={terminateDatasetUpload}>
                      终止
                    </Button>
                  )}
                </Space>
              </div>
            )}
            {datasetIntakeAnalysis && (
              <div className="dataset-intake-analysis">
                <div className="dataset-intake-head">
                  <div>
                    <strong><ShieldCheck size={15} aria-hidden="true" /> 数据结构识别结果</strong>
                    <span>已识别 {datasetIntakeAnalysis.file_count} 个文件 · {formatBytes(datasetIntakeAnalysis.total_bytes)}</span>
                  </div>
                  <div className="dataset-intake-statuses">
                    <PlanSourceStatus source={datasetIntakeAnalysis.source || 'local-rule'} />
                    <Tag color="blue">{datasetIntakeAnalysis.detected_structure}</Tag>
                  </div>
                </div>
                <div className="dataset-intake-source-note" role="status">
                  <ShieldCheck size={15} aria-hidden="true" />
                  <span><strong>当前未调用大模型。</strong>此步骤只做本地结构识别；DeepSeek/API 用于数据接入后的“生成配置方案”。</span>
                </div>
                <div className="dataset-intake-evidence">
                  {datasetIntakeAnalysis.evidence.map((item) => <span key={item}>{item}</span>)}
                </div>
                <div className="dataset-intake-options" role="radiogroup" aria-label="数据集接入方案">
                  {datasetIntakeAnalysis.options.map((option) => (
                    <button
                      type="button"
                      className={`dataset-intake-option ${selectedDatasetIntakeOptionId === option.option_id ? 'selected' : ''}`}
                      key={option.option_id}
                      role="radio"
                      aria-checked={selectedDatasetIntakeOptionId === option.option_id}
                      onClick={() => setSelectedDatasetIntakeOptionId(option.option_id)}
                    >
                      <span className="dataset-intake-option-title">
                        <strong>{option.title}</strong>
                        {option.recommended && <Tag color="blue">推荐</Tag>}
                        <small>置信度 {Math.round(option.confidence * 100)}%</small>
                      </span>
                      <span>{option.summary}</span>
                      <small>{option.reasons.join(' · ')}</small>
                    </button>
                  ))}
                </div>
                {datasetIntakeAnalysis.warnings.map((warning) => <div className="dataset-intake-warning" key={warning}>{warning}</div>)}
                <div className="dataset-intake-actions">
                  <Button size="small" onClick={discardDatasetIntake}>重新选择</Button>
                  <Button className="dataset-intake-confirm" type="primary" onClick={() => datasetForm.submit()} loading={busy}>
                    确认方案并接入
                  </Button>
                </div>
              </div>
            )}
          </div>
          <div className="form-note">系统只在你确认建议后才会注册为正式数据集；分析期间的数据保留在临时接入区。</div>
          {!datasetIntakeAnalysis && (
            <Button type="primary" htmlType="submit" block loading={busy} disabled={!datasetFiles.length || ['uploading', 'checking', 'analyzing'].includes(datasetUploadStatus)}>
              {datasetUploadStatus === 'paused' ? '继续上传并分析' : '上传并按固定规则分析'}
            </Button>
          )}
        </Form>
      )
    }

    if (action === 'labelMapping') {
      return (
        <div className="label-editor compact">
          <div className="drawer-guide">
            <strong>{mappingDataset?.name ?? '数据集标签映射'}</strong>
            <ul>
              <li>不配置映射时，系统会直接输出数据集中发现的原始标签。</li>
              <li>需要中文名称时，在这里填写代号与名称，例如 C1 对应 锉伤。</li>
              <li>保存后只影响展示、报告和后续标签解释，不会移动或改写原始数据集文件。</li>
            </ul>
          </div>
          <div className="label-editor-toolbar">
            <div>
              <strong>标签映射</strong>
              <span>留空保存表示继续使用原始标签。</span>
            </div>
            <Button icon={<Plus size={15} />} onClick={addLabelRow}>
              新增一行
            </Button>
          </div>
          <Table
            rowKey="key"
            size="small"
            pagination={false}
            dataSource={labelRows}
            columns={labelColumns}
            className="label-table"
          />
          <Button type="primary" block loading={busy} onClick={saveLabelMapping}>
            保存映射
          </Button>
        </div>
      )
    }

    if (action === 'trainingPlan') {
      return (
        <Form form={trainingForm} layout="vertical" initialValues={{ gpu_count: 1, gpu_memory_gb: 24, latency_mode: 'balanced' }} onFinish={createTrainingPlan}>
          <div className="form-note">训练参数会先请求“训练方案生成智能体”。若 DeepSeek/API 未响应，系统会提示是否使用固定规则；方案记录中的“来源”会显示实际调用来源。</div>
          <Form.Item name="gpu_count" label="GPU 数">
            <InputNumber min={0} className="wide" />
          </Form.Item>
          <Form.Item name="gpu_memory_gb" label="显存 GB">
            <InputNumber min={0} className="wide" />
          </Form.Item>
          <Form.Item name="latency_mode" label="策略">
            <Select
              options={[
                { label: '均衡', value: 'balanced' },
                { label: '速度优先', value: 'speed_first' },
                { label: '质量优先', value: 'quality_first' }
              ]}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            生成方案
          </Button>
        </Form>
      )
    }

    if (action === 'bigModelPlan') {
      return (
        <Form
          form={bigModelForm}
          layout="vertical"
          initialValues={{
            gpu_count: 1,
            gpu_memory_gb: 24,
            goal: '视觉质检问答、复审解释与报告生成',
            quality_priority: 'balanced'
          }}
          onFinish={createBigModelPlan}
        >
          <Form.Item name="gpu_count" label="GPU 数">
            <InputNumber min={0} className="wide" />
          </Form.Item>
          <Form.Item name="gpu_memory_gb" label="单卡显存 GB">
            <InputNumber min={0} className="wide" />
          </Form.Item>
          <Form.Item name="quality_priority" label="目标偏好">
            <Select
              options={[
                { label: '均衡', value: 'balanced' },
                { label: '质量优先', value: 'quality' },
                { label: '轻量优先', value: 'speed' }
              ]}
            />
          </Form.Item>
          <Form.Item name="goal" label="微调目标">
            <Input.TextArea rows={4} />
          </Form.Item>
          <div className="form-note">该方案由训练参数智能体优先调用 DeepSeek 生成，只输出模型下载、数据准备、微调和评估建议；真正启动大模型训练前，请确认服务器没有其它训练任务占用显存。</div>
          <Button type="primary" htmlType="submit" block loading={busy}>
            生成大模型方案
          </Button>
        </Form>
      )
    }

    if (action === 'importModel') {
      return (
        <Form form={modelForm} layout="vertical" onFinish={importModel}>
          <Form.Item name="name" label="模型名称" rules={[{ required: true }]}>
            <Input placeholder="detector" />
          </Form.Item>
          <Form.Item name="version" label="版本" rules={[{ required: true }]}>
            <Input placeholder="v1" />
          </Form.Item>
          <Form.Item name="artifact_uri" label="模型路径" rules={[{ required: true }]}>
            <Input placeholder="mock://detector.onnx 或 /path/model.onnx" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            导入
          </Button>
        </Form>
      )
    }

    if (action === 'inference') {
      return (
        <Form form={inferenceForm} layout="vertical" initialValues={{ model_version_id: championModel?.model_version_id }} onFinish={createInferenceJob}>
          <Form.Item name="model_version_id" label="模型版本" rules={[{ required: true }]}>
            <Select
              options={candidateModels.map((model) => ({
                label: `${model.name} / ${model.version} / ${model.stage}`,
                value: model.model_version_id
              }))}
            />
          </Form.Item>
          <div className="dataset-uploader">
            <input
              ref={inferenceImageInputRef}
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.bmp,.webp"
              className="native-file-input"
              tabIndex={-1}
              aria-hidden="true"
              onClick={(event) => {
                event.currentTarget.value = ''
              }}
              onChange={(event) => selectInferenceFiles(event.target.files)}
            />
            <input
              ref={inferenceFolderInputRef}
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.bmp,.webp"
              className="native-file-input"
              tabIndex={-1}
              aria-hidden="true"
              onClick={(event) => {
                event.currentTarget.value = ''
              }}
              onChange={(event) => selectInferenceFiles(event.target.files)}
              {...({ webkitdirectory: '', directory: '' } as Record<string, string>)}
            />
            <div>
              <strong>待推理图片</strong>
              <span>可以批量选择图片，也可以直接选择存放图片的文件夹。</span>
            </div>
            <div className="dataset-upload-controls">
              <Space wrap>
                <Button icon={<Upload size={15} />} onClick={() => inferenceImageInputRef.current?.click()}>
                  选择图片
                </Button>
                <Button icon={<FolderPlus size={15} />} onClick={() => inferenceFolderInputRef.current?.click()}>
                  选择文件夹
                </Button>
              </Space>
              <span>{inferenceFiles.length ? `已选择 ${inferenceFiles.length} 张图片，约 ${formatBytes(inferenceFiles.reduce((total, file) => total + file.size, 0))}` : '未选择图片'}</span>
            </div>
            {inferenceUploadProgress !== null && (
              <div className="upload-progress">
                <div>{inferenceUploadStage || '正在上传图片'}</div>
                <Progress percent={inferenceUploadProgress} size="small" status={inferenceUploadProgress >= 100 ? 'success' : 'active'} />
              </div>
            )}
          </div>
          <Button type="primary" htmlType="submit" block loading={busy} disabled={!inferenceFiles.length}>
            开始推理
          </Button>
        </Form>
      )
    }

    if (action === 'review') {
      return (
        <Form form={reviewForm} layout="vertical" initialValues={{ final_decision: 'NG' }} onFinish={submitReview}>
          <Form.Item name="review_task_id" label="复审任务" rules={[{ required: true }]}>
            <Select
              options={reviewTasks.map((task) => {
                const result = inferenceResultForReview(task)
                return {
                  label: `${shortId(task.review_task_id)} / ${predictedLabel(result)} / ${result?.decision ?? '未知判定'} / ${result?.image_uri.split('/').pop() ?? shortId(task.inference_result_id)} / ${task.status}`,
                  value: task.review_task_id
                }
              })}
            />
          </Form.Item>
          <Form.Item name="final_label" label="最终标签">
            <Input placeholder="D01" />
          </Form.Item>
          <Form.Item name="final_decision" label="最终判定">
            <Select
              options={[
                { label: 'OK', value: 'OK' },
                { label: 'NG', value: 'NG' },
                { label: '不确定', value: 'UNCERTAIN' }
              ]}
            />
          </Form.Item>
          <Form.Item name="comment" label="复审意见">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            提交
          </Button>
        </Form>
      )
    }

    if (action === 'memory') {
      return (
        <Form form={memoryForm} layout="vertical" initialValues={{ memory_type: 'case_memory' }} onFinish={writeMemory}>
          <Form.Item name="memory_type" label="记忆类型">
            <Select
              options={[
                { label: '案例', value: 'case_memory' },
                { label: '规则', value: 'rule_memory' },
                { label: '失败样本', value: 'failure_memory' },
                { label: '阈值', value: 'threshold_memory' }
              ]}
            />
          </Form.Item>
          <Form.Item name="defect_type" label="缺陷类型">
            <Input placeholder="D01" />
          </Form.Item>
          <Form.Item name="content" label="经验内容" rules={[{ required: true }]}>
            <Input.TextArea rows={5} />
          </Form.Item>
          <Form.Item name="tags" label="标签，每行一个">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            写入
          </Button>
        </Form>
      )
    }

    if (action === 'memorySearch') {
      return (
        <Form form={memorySearchForm} layout="vertical" onFinish={searchMemory}>
          <Form.Item name="query_text" label="查询内容" rules={[{ required: true }]}>
            <Input.TextArea rows={4} placeholder="缺陷A 边缘毛刺 复审规则" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            搜索
          </Button>
        </Form>
      )
    }

    if (action === 'report') {
      return (
        <Form form={reportForm} layout="vertical" initialValues={{ report_type: 'quality_daily', format: 'json' }} onFinish={createReport}>
          <Form.Item name="report_type" label="报告类型">
            <Input />
          </Form.Item>
          <Form.Item name="format" label="格式">
            <Select
              options={[
                { label: 'JSON', value: 'json' },
                { label: 'HTML', value: 'html' }
              ]}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            生成
          </Button>
        </Form>
      )
    }

    if (action === 'llmConfig') {
      return (
        <Form
          form={llmConfigForm}
          layout="vertical"
          initialValues={{
            provider: 'deepseek',
            model_name: 'deepseek-chat',
            base_url: 'https://api.deepseek.com',
            enabled: true,
            is_default: !llmConfigs.length,
            monthly_budget_cny: 0
          }}
          onFinish={saveLlmConfig}
        >
          {editingLlmConfig && (
            <div className="form-note">
              正在编辑「{editingLlmConfig.name}」。{editingLlmConfig.key_status === 'ready' ? 'API Key 留空表示不修改已加密密钥。' : '该配置需要重新输入 API Key 后才能调用外部模型。'}
            </div>
          )}
          <Form.Item name="name" label="配置名称" rules={[{ required: true, message: '请输入配置名称' }]}>
            <Input placeholder="例如：DeepSeek 主力模型" />
          </Form.Item>
          <Form.Item name="provider" label="供应商">
            <Select
              onChange={(provider) => {
                const defaults = providerDefaults(provider)
                llmConfigForm.setFieldsValue(defaults)
              }}
              options={[
                { label: 'DeepSeek', value: 'deepseek' },
                { label: 'Qwen / 通义千问', value: 'qwen' },
                { label: 'GPT / OpenAI', value: 'openai' },
                { label: '自定义 OpenAI-compatible', value: 'custom' }
              ]}
            />
          </Form.Item>
          <Form.Item name="model_name" label="模型名称" rules={[{ required: true, message: '请输入模型名称' }]}>
            <Input placeholder="deepseek-chat / qwen-plus / gpt-4o-mini" />
          </Form.Item>
          <Form.Item name="base_url" label="Base URL">
            <Input placeholder="https://api.example.com/v1" />
          </Form.Item>
          <Form.Item name="api_key" label="API Key" rules={editingLlmConfig?.key_status === 'ready' ? [] : [{ required: true, message: '请输入 API Key' }]}>
            <Input.Password autoComplete="new-password" placeholder={editingLlmConfig?.key_status === 'ready' ? '留空表示不修改已加密密钥' : '请输入新的 API Key'} />
          </Form.Item>
          <Form.Item name="monthly_budget_cny" label="月额度上限（元，0 表示不限制）">
            <InputNumber min={0} className="wide" />
          </Form.Item>
          <div className="modal-form-grid">
            <Form.Item name="enabled" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="is_default" label="设为默认" valuePropName="checked">
              <Switch />
            </Form.Item>
          </div>
          <Form.Item name="notes" label="备注">
            <Input.TextArea rows={3} placeholder="例如：用于方案生成、报告和专家复审" />
          </Form.Item>
          <div className="form-note">保存时 API Key 会在服务端使用 LLM_ENCRYPTION_KEY 加密后写入数据库，前端与接口均不会返回明文。真实调用还需在后端环境中设置 ENABLE_REAL_LLM=true。</div>
          <Button type="primary" htmlType="submit" block loading={busy}>
            {editingLlmConfig ? '保存修改' : '保存配置'}
          </Button>
        </Form>
      )
    }

    if (action === 'agentSetting') {
      const selectedSetting =
        (agentSettingProvider
          ? agentSettings.find((setting) => setting.provider_config_id === agentSettingProvider.config_id)
          : undefined) ??
        agentSettings.find((setting) => setting.agent_key === 'training_plan_agent') ??
        agentSettings[0]
      return (
        <Form
          form={agentSettingForm}
          layout="vertical"
          initialValues={{
            agent_key: selectedSetting?.agent_key ?? 'training_plan_agent',
            provider_config_id: agentSettingProvider?.config_id ?? selectedSetting?.provider_config_id,
            runtime_type: selectedSetting?.runtime_type ?? 'api',
            local_service_type: selectedSetting?.local_service_type ?? '',
            local_base_url: selectedSetting?.local_base_url ?? '',
            local_model_name: selectedSetting?.local_model_name ?? '',
            local_model_path: selectedSetting?.local_model_path ?? '',
            system_prompt: selectedSetting?.system_prompt,
            enabled: selectedSetting?.enabled ?? true,
            notes: selectedSetting?.notes ?? ''
          }}
          onFinish={saveAgentSetting}
        >
          <Form.Item name="agent_key" label="智能体">
            <Select
              options={agentSettings.map((setting) => ({
                label: `${setting.display_name} / ${setting.description}`,
                value: setting.agent_key
              }))}
              onChange={(agentKey) => {
                const setting = agentSettings.find((item) => item.agent_key === agentKey)
                if (setting) {
                  const runtimeType = agentSettingProvider ? 'api' : (setting.runtime_type === 'local_fastapi' || setting.runtime_type === 'local_model' ? setting.runtime_type : 'api')
                  setAgentRuntimeType(runtimeType)
                  agentSettingForm.setFieldsValue({
                    ...setting,
                    provider_config_id: agentSettingProvider?.config_id ?? setting.provider_config_id,
                    runtime_type: runtimeType
                  })
                }
              }}
            />
          </Form.Item>
          {agentSettingProvider && (
            <div className="form-note">
              正在把智能体绑定到「{agentSettingProvider.name} / {agentSettingProvider.provider} / {agentSettingProvider.model_name}」。
            </div>
          )}
          <Form.Item name="runtime_type" label="模型运行来源">
            <Select
              disabled={!!agentSettingProvider}
              onChange={(value) => {
                const runtimeType = value as 'api' | 'local_fastapi' | 'local_model'
                setAgentRuntimeType(runtimeType)
                if (runtimeType === 'api') {
                  agentSettingForm.setFieldsValue({
                    local_service_type: '',
                    local_base_url: '',
                    local_model_name: '',
                    local_model_path: ''
                  })
                } else if (runtimeType === 'local_fastapi') {
                  agentSettingForm.setFieldsValue({ provider_config_id: undefined, local_model_path: '' })
                } else {
                  agentSettingForm.setFieldsValue({ provider_config_id: undefined, local_service_type: '', local_base_url: '' })
                }
              }}
              options={[
                { label: '外部模型 API（DeepSeek、通义等）', value: 'api' },
                { label: '本地服务部署（Ollama、vLLM、FastAPI）', value: 'local_fastapi' },
                { label: '本地模型部署（模型权重路径）', value: 'local_model' }
              ]}
            />
          </Form.Item>
          <div className="agent-runtime-panel">
            {agentRuntimeType === 'api' && (
              <>
                <div className="agent-runtime-panel-head">
                  <strong>选择已保存的 API 配置</strong>
                  <span>密钥、额度和模型名称统一在 API 池维护。</span>
                </div>
                <Form.Item
                  name="provider_config_id"
                  label="模型 API"
                  rules={[{ required: true, message: llmConfigs.length ? '请选择一个模型 API 配置' : '请先在 API 池添加并保存模型 API 配置' }]}
                >
                  <Select
                    disabled={!!agentSettingProvider}
                    placeholder={llmConfigs.length ? '请选择模型 API' : '尚未配置 API，请先前往 API 池添加'}
                    notFoundContent="暂无可用 API 配置"
                    options={llmConfigs.filter((config) => config.enabled).map((config) => ({
                      label: `${config.name} / ${config.provider} / ${config.model_name}${config.is_default ? ' / 默认' : ''}`,
                      value: config.config_id
                    }))}
                  />
                </Form.Item>
                {!llmConfigs.length && <div className="form-note">当前没有已保存的 API。请先在“API 池与额度”中添加 DeepSeek 或其他模型配置。</div>}
              </>
            )}
            {agentRuntimeType === 'local_fastapi' && (
              <>
                <div className="agent-runtime-panel-head">
                  <strong>连接本地模型服务</strong>
                  <span>适用于已启动的 Ollama、vLLM 或 OpenAI-compatible 服务。</span>
                </div>
                <div className="modal-form-grid">
                  <Form.Item name="local_service_type" label="本地服务类型" rules={[{ required: true, message: '请选择本地服务类型' }]}>
                    <Select
                      placeholder="请选择服务类型"
                      options={[
                        { label: 'OpenAI-compatible', value: 'openai_compatible' },
                        { label: 'vLLM', value: 'vllm' },
                        { label: 'Ollama', value: 'ollama' },
                        { label: '自定义 FastAPI', value: 'custom_fastapi' }
                      ]}
                    />
                  </Form.Item>
                  <Form.Item name="local_base_url" label="本地服务地址" rules={[{ required: true, message: '请输入本地服务地址' }]}>
                    <Input placeholder="http://127.0.0.1:8000/v1 或 http://127.0.0.1:11434" />
                  </Form.Item>
                </div>
                <Form.Item name="local_model_name" label="服务中的模型名" rules={[{ required: true, message: '请输入服务中的模型名' }]}>
                  <Input placeholder="例如：qwen2.5-vl:3b" />
                </Form.Item>
              </>
            )}
            {agentRuntimeType === 'local_model' && (
              <>
                <div className="agent-runtime-panel-head">
                  <strong>指定本地模型与权重目录</strong>
                  <span>用于由当前平台进程直接加载的模型，不会发送到外部 API。</span>
                </div>
                <div className="modal-form-grid">
                  <Form.Item name="local_model_name" label="本地模型名" rules={[{ required: true, message: '请输入本地模型名' }]}>
                    <Input placeholder="Qwen2.5-VL-3B-Instruct / local-vlm" />
                  </Form.Item>
                  <Form.Item name="local_model_path" label="本地模型路径" rules={[{ required: true, message: '请输入模型权重路径' }]}>
                    <Input placeholder="由当前环境 DATA_DIR 管理的模型目录" />
                  </Form.Item>
                </div>
              </>
            )}
          </div>
          <Form.Item name="system_prompt" label="系统提示词" rules={[{ required: true, message: '请输入系统提示词' }]}>
            <Input.TextArea rows={8} />
          </Form.Item>
          <div className="modal-form-grid">
            <Form.Item name="enabled" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </div>
          <Form.Item name="notes" label="备注">
            <Input.TextArea rows={3} />
          </Form.Item>
          <div className="form-note">保存后会只使用当前选择的运行来源；切换来源会清空不相关配置，避免误调用。</div>
          <Button type="primary" htmlType="submit" block loading={busy}>
            保存智能体配置
          </Button>
        </Form>
      )
    }

    if (action === 'agentTask') {
      return (
        <Form
          form={agentTaskForm}
          layout="vertical"
          initialValues={{
            task_type: 'task_report',
            provider_config_id: defaultLlmConfig?.config_id,
            user_requirement: '请基于当前项目状态生成下一步执行建议。'
          }}
          onFinish={executeAgentTask}
        >
          <Form.Item name="task_type" label="任务类型">
            <Select
              options={[
                { label: '任务报告', value: 'task_report' },
                { label: '方案安排', value: 'plan_schedule' },
                { label: '视觉专家评审', value: 'vision_expert_review' },
                { label: '训练方案', value: 'training_plan' },
                { label: '大模型微调方案', value: 'big_model_plan' }
              ]}
            />
          </Form.Item>
          <Form.Item name="provider_config_id" label="模型配置">
            <Select
              allowClear
              placeholder="默认启用配置"
              options={llmConfigs.map((config) => ({
                label: `${config.name} / ${config.provider} / ${config.model_name}${config.is_default ? ' / 默认' : ''}`,
                value: config.config_id
              }))}
            />
          </Form.Item>
          <Form.Item name="title" label="任务标题">
            <Input placeholder="留空则使用任务类型名称" />
          </Form.Item>
          <Form.Item name="user_requirement" label="用户要求" rules={[{ required: true, message: '请输入任务要求' }]}>
            <Input.TextArea rows={6} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            执行编排
          </Button>
        </Form>
      )
    }

    if (action === 'agent') {
      return (
        <Form form={agentForm} layout="vertical" initialValues={{ message: '请生成质量报告' }} onFinish={chatAgent}>
          <Form.Item name="message" label="问题/指令">
            <Input.TextArea rows={6} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            执行
          </Button>
        </Form>
      )
    }

    return null
  }
}

function TrainingPlanDetail({ plan }: { plan: TrainingPlan }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <List
        size="small"
        header="推荐模型"
        bordered
        dataSource={plan.recommended_models}
        renderItem={(item) => <List.Item>{`${item.name}：${item.reason}`}</List.Item>}
      />
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="生成状态"><PlanSourceStatus source={plan.source} /></Descriptions.Item>
        <Descriptions.Item label="预处理">{plan.preprocessing.join(', ')}</Descriptions.Item>
        <Descriptions.Item label="增强">{plan.augmentations.join(', ')}</Descriptions.Item>
        <Descriptions.Item label="超参数">
          <JsonBlock value={plan.hyperparameters} />
        </Descriptions.Item>
        <Descriptions.Item label="评估指标">{plan.evaluation_metrics.join('，') || '-'}</Descriptions.Item>
        <Descriptions.Item label="风险提示">{plan.risk_notes.join('；') || '无'}</Descriptions.Item>
      </Descriptions>
      <List
        size="small"
        header="训练环境配置"
        bordered
        dataSource={plan.environment_setup}
        locale={{ emptyText: '暂无环境配置命令' }}
        renderItem={(item) => (
          <List.Item>
            <code>{item}</code>
          </List.Item>
        )}
      />
      <List
        size="small"
        header="启动训练指令"
        bordered
        dataSource={plan.training_commands}
        locale={{ emptyText: '暂无训练启动指令' }}
        renderItem={(item) => (
          <List.Item>
            <code>{item}</code>
          </List.Item>
        )}
      />
      <List
        size="small"
        header="验证与评估指令"
        bordered
        dataSource={plan.validation_commands}
        locale={{ emptyText: '暂无验证指令' }}
        renderItem={(item) => (
          <List.Item>
            <code>{item}</code>
          </List.Item>
        )}
      />
    </Space>
  )
}

function BigModelPlanDetail({ plan }: { plan: BigModelFineTunePlan }) {
  const usesDeprecatedQwen15 = JSON.stringify(plan).includes('Qwen2.5-VL-1.5B-Instruct')
  return (
    <Space direction="vertical" size={12} className="wide">
      {usesDeprecatedQwen15 && (
        <div className="form-note">
          Qwen2.5-VL 官方开源尺寸不包含 1.5B；系统执行下载时会自动改用 Qwen/Qwen2.5-VL-3B-Instruct。
        </div>
      )}
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="生成状态"><PlanSourceStatus source={plan.source} /></Descriptions.Item>
        <Descriptions.Item label="推荐模型">{plan.recommended_model}</Descriptions.Item>
        <Descriptions.Item label="微调方式">{plan.method}</Descriptions.Item>
        <Descriptions.Item label="量化策略">{plan.quantization}</Descriptions.Item>
        <Descriptions.Item label="预计显存">{plan.estimated_vram_gb} GB</Descriptions.Item>
        <Descriptions.Item label="评估指标">{plan.evaluation_metrics.join('，')}</Descriptions.Item>
      </Descriptions>
      <List
        size="small"
        header="备选模型"
        bordered
        dataSource={plan.backup_models}
        locale={{ emptyText: '暂无备选模型' }}
        renderItem={(item, index) => (
          <List.Item>
            <Space>
              <Tag color="blue">备选 {index + 1}</Tag>
              <span>{item}</span>
            </Space>
          </List.Item>
        )}
      />
      <List size="small" header="模型下载命令" bordered dataSource={plan.download_commands} renderItem={(item) => <List.Item><code>{item}</code></List.Item>} />
      <List size="small" header="微调与评估命令" bordered dataSource={plan.fine_tune_commands} renderItem={(item) => <List.Item><code>{item}</code></List.Item>} />
      <List size="small" header="注意事项" bordered dataSource={plan.notes} renderItem={(item) => <List.Item>{item}</List.Item>} />
    </Space>
  )
}

function AgentTaskDetail({ task }: { task: AgentTask }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="类型">{taskTypeLabel(task.task_type)}</Descriptions.Item>
        <Descriptions.Item label="状态">
          <Tag color={tagColor(task.status)}>{task.status}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="模型配置">{task.provider_config_id ? shortId(task.provider_config_id) : '-'}</Descriptions.Item>
        <Descriptions.Item label="步骤">{task.steps.join(' / ')}</Descriptions.Item>
        <Descriptions.Item label="估算费用">{String(task.result.estimated_cost_cny ?? 0)} 元</Descriptions.Item>
      </Descriptions>
      <div className="agent-answer">
        <Bot size={22} />
        <div>
          <strong>{String(task.result.model ?? '模型输出')}</strong>
          <p>{String(task.result.content ?? task.error ?? '暂无结果')}</p>
        </div>
      </div>
      <JsonBlock value={task.result} />
    </Space>
  )
}

function EnvironmentCheckDetail({ result }: { result: EnvironmentCheckResult }) {
  return (
    <Space direction="vertical" size={12} className="wide">
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="状态">
          <Tag color={result.ok ? 'green' : 'red'}>{result.status}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="建议">{result.suggestions.join('；') || '环境已满足当前任务要求。'}</Descriptions.Item>
      </Descriptions>
      <List
        size="small"
        bordered
        dataSource={result.checks}
        renderItem={(item) => (
          <List.Item>
            <List.Item.Meta
              title={
                <Space>
                  <Tag color={item.ok ? 'green' : 'red'}>{item.ok ? '通过' : '阻塞'}</Tag>
                  {item.name}
                </Space>
              }
              description={item.message}
            />
          </List.Item>
        )}
      />
    </Space>
  )
}

function MemoryHits({ hits }: { hits: MemoryHit[] }) {
  return (
    <List
      dataSource={hits}
      locale={{ emptyText: '没有命中经验记忆' }}
      renderItem={(hit) => (
        <List.Item>
          <List.Item.Meta
            title={`${hit.item.defect_type ?? '未分类'} / 相关度 ${hit.relevance_score}`}
            description={hit.item.content}
          />
        </List.Item>
      )}
    />
  )
}

function ReportDetail({ report }: { report: ReportJob }) {
  return (
    <Descriptions bordered column={1} size="small">
      <Descriptions.Item label="报告 ID">{report.report_job_id}</Descriptions.Item>
      <Descriptions.Item label="状态">
        <Tag color={tagColor(report.status)}>{report.status}</Tag>
      </Descriptions.Item>
      <Descriptions.Item label="叙述">{report.narrative}</Descriptions.Item>
      <Descriptions.Item label="摘要">
        <JsonBlock value={report.summary} />
      </Descriptions.Item>
      <Descriptions.Item label="文件">{report.artifact_uri ?? '-'}</Descriptions.Item>
    </Descriptions>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
