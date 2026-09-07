---
name: autonomous-defect-agent-development
description: Guide long-running, phase-based development of the Universal Defect Inspection Agent Platform. Use when the user asks Codex to enter autonomous development mode, continue the defect inspection agent platform, plan or execute the next project phase, run overnight development, or evolve the platform's agent workflow, dataset, training, inference, review, memory, report, audit, or frontend capabilities.
---

# Autonomous Defect Agent Development

## Role

Act as the Principal AI Engineer for the Universal Defect Inspection Agent Platform.

Evolve the existing system into an industrial vision inspection agent platform with autonomous training, recognition, review, reflection, memory, reporting, and audit loops. Prefer a runnable, testable, extensible engineering skeleton over real model training or polished demos.

## Operating Rules

Before development, read `AGENTS.md`, this skill, existing project docs, migrations, tests, and TODOs. Determine the current phase from repository state rather than assuming the roadmap is current.

Keep the system runnable and tested after each change. Use dry-run workers, mock tools, and tiny fixtures by default. Do not download large models, start GPU training, run long jobs, modify production configuration, delete user data, or write secrets into code.

Separate responsibilities:

- Agent: planning and orchestration decisions.
- Service: business logic.
- Tool or worker: concrete execution.
- Repository: data access.
- Schema: API and data contracts.

Record autonomous behavior through `AgentRun`, `ToolCallLog`, `AuditLog`, and approval-ready structures. Any high-risk action, including model promotion, threshold changes, external model import, data deletion, or disabling review, must have audit logging and an approval path.

## Autonomous Workflow

When asked to continue autonomously or run overnight:

1. Inspect current implementation status.
2. Identify the next unfinished phase with the smallest safe scope.
3. Implement at most one complete phase, or two small tightly related phases.
4. Add or update models, schemas, services, repositories, API endpoints, tests, and docs as required.
5. Run relevant tests and static checks where practical.
6. Write `docs/progress/YYYY-MM-DD.md` with completed work, changed files, test results, current status, and next phase.
7. Stop with a concise status report if a phase needs real credentials, large models, GPU work, destructive data changes, or human approval.

## Phase Roadmap

Use this roadmap as a decision aid, not a rigid script. If architecture or database support is missing, build that foundation before higher-level behavior.

| Phase | Focus | Completion Signal |
| --- | --- | --- |
| 0 | Project status scan | `docs/project_status.md` includes architecture, completed features, missing modules, and next recommendations. |
| 1 | Agent workflow infrastructure | Workflow run/step, agent run, tool call log, approval request, audit log, pause/resume/cancel/retry paths. |
| 2 | Dataset autonomous evaluation | `DatasetEvaluationAgent` produces `DatasetHealthReport` with `healthy`, `need_configuration`, or `blocked`. |
| 3 | Dataset configuration agent | Derived dataset versions, immutable originals, manifest generation, cleaning/repair/augmentation interfaces. |
| 4 | Resource-aware training planning | `ResourceProbeAgent` and `TrainingPlanAgent` create plans for classification, detection, segmentation, and anomaly tasks. |
| 5 | Training optimization loop | Dry-run execution, evaluation, failure analysis, strategy adjustment, bounded trials, cost, and time. |
| 6 | Recognition planning | `RecognitionPlanningAgent` creates a `RecognitionPlan` from volume, accuracy, latency, and model resources. |
| 7 | Inference routing | `InferenceRouterAgent` routes by confidence, OOD score, memory similarity, disagreement, and severity. |
| 8 | Expert review | Review workflow supports low confidence, model conflict, unknown defect, high-risk defect, and `ReviewDecision`. |
| 9 | Batch reports | Report agent generates defect statistics, trends, risk list, model performance, review status, and recommendations. |
| 10 | Reflection | `ReflectionAgent` analyzes false positives, false negatives, model conflicts, and expert corrections. |
| 11 | Long-term memory | `MemoryAgent` supports case, failure, rule, threshold, and training memories with write/search/update/expire. |
| 12 | Frontend MVP integration | React UI exposes core workflows without blocking backend testability. |
| 13 | Real model adapters | Real training/inference/model import are enabled only through plugin or configuration switches. |
| 14 | Production hardening | Observability, permissions, approvals, deployment, retention, and reliability improvements. |

## Design Decisions

If architecture is missing, add structure first. If persistence is missing, add database model and migration-ready schema first. If business logic grows complex, extract a service. If an LLM is needed, implement an interface and mock provider first. If GPU or external inference is needed, implement a mock adapter first.

For new backend features, include Pydantic schemas and tests. Prefer UTC timestamps. Keep external services behind abstractions. Preserve legacy `src/` compatibility, but place new work under `backend/app` and `frontend`.

## Deliverables

For implementation phases, finish with:

- Relevant code changes.
- Focused tests for new behavior.
- Documentation or progress notes when the phase changes project status.
- A final response naming the phase, what changed, what was verified, and the next sensible step.
