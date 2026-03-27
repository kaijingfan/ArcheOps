---
name: sop-monitor
description: Use when the user wants to audit service observability or wants build tips for adding compliant monitoring. Covers logs, metrics, traces, alerts, dashboards, SLOs, ownership, and production incident readiness.
---

# SOP Monitor

> Maturity: `mature` — production-oriented monitoring guidance, condition modules, and worked examples are all present.

## Overview

Use this skill for observability review and monitoring design. It supports:

- `audit`: assess whether current logs, metrics, traces, dashboards, and alerts are sufficient.
- `build tips`: design a monitoring baseline that is practical and complete enough for production use.

## Workflow

1. Detect the runtime, deployment model, and critical request or job paths.
2. Inspect current instrumentation, dashboards, alert rules, and runbooks.
3. Detect condition triggers:
   - Async workers / queues / CronJobs → load [references/conditional-async-jobs.md](references/conditional-async-jobs.md)
   - AI / Science pipelines / model-serving → load [references/conditional-ai-science.md](references/conditional-ai-science.md)
4. Choose `audit` or `build tips`.
5. Recommend only the minimum observability set that improves detection and debugging.

## Document Structure

```text
references/
├── audit-checklist.md          # 通用监控审计清单（P0/P1/P2 分层）
├── build-tips.md               # 通用监控建设指南
├── conditional-async-jobs.md   # 条件触发：队列 / Worker / CronJob / Batch
├── conditional-ai-science.md   # 条件触发：模型服务 / 科学计算 / GPU 流水线
└── examples/                   # 实战示例（告警、仪表盘、runbook）
```

## Audit

Inspect at minimum:

- Structured logging fields and correlation IDs.
- Service-level metrics for throughput, latency, errors, saturation, and queue depth if applicable.
- Tracing coverage on request boundaries and downstream calls.
- Alert quality: actionable, deduplicated, tied to ownership.
- Dashboard coverage for request path, dependencies, and deployment health.

Use the detailed checklist in [references/audit-checklist.md](references/audit-checklist.md).

## Build Tips

When the user wants guidance:

- Start from failure modes and SLOs.
- Instrument the golden path first.
- Define alerting for user-visible symptoms before deep infrastructure detail.
- Ensure every alert has an owner and a first debugging step.

Use the patterns in [references/build-tips.md](references/build-tips.md).

## Reference Examples

| Example | Covers |
|---------|--------|
| [symptom-first-alerting.md](references/examples/symptom-first-alerting.md) | 从资源告警转向用户症状优先 |
| [queue-backlog-runbook.md](references/examples/queue-backlog-runbook.md) | 队列积压、worker 失败和 runbook 收口 |
| [gpu-pipeline-observability.md](references/examples/gpu-pipeline-observability.md) | 模型服务 / GPU 流水线的指标、告警与成本观测 |

## Output Requirements

For `audit`, return:

1. Current observability coverage.
2. Blind spots and noisy alerts ordered by operational risk.
3. Missing dashboards, metrics, or traces.
4. A minimum remediation plan.

For `build tips`, return:

1. Core telemetry to add.
2. Example dashboard and alert categories.
3. SLO suggestions and rollout order.

## Notes

- Monitoring is not complete if it only has infra CPU and memory graphs.
- Prefer a small number of trustworthy alerts over a large noisy set.
- Include async jobs, queues, and scientific batch pipelines when they are business-critical.
- Prefer monitoring that shortens debugging time, not telemetry that only looks sophisticated.
