---
name: sop-deploy
description: Use when the user wants to audit CI/CD and deployment compliance or wants build tips for creating deploy scripts, pipelines, and release workflows. Covers container build, artifact flow, environment promotion, Kubernetes manifests, rollout safety, rollback, shared storage, and deployment automation.
---

# SOP Deploy

> Maturity: `mature` — production-oriented deploy guidance, condition modules, and worked examples are all present.

## Overview

Use this skill for delivery-pipeline and deployment review. It supports:

- `audit`: inspect current CI/CD and deployment design for production compliance.
- `build tips`: design a practical deployment suite, pipeline, and release flow for the current service.

## Workflow

1. Detect deployment target (K8s, ML Platform, bare metal), CI platform, and artifact registry.
2. Identify service type: frontend+backend (web app) vs backend-only.
3. Inspect Dockerfile, K8s manifests, deploy scripts, pipeline files, and environment configs.
4. Detect shared storage (NAS / vePFS) and network exposure (Ingress / LoadBalancer).
5. Choose `audit` or `build tips`.
6. Load conditional modules based on detected stack:
   - K8s 部署 → 通用 K8s 检查
   - 前后端分离 + 外网访问 → conditional-ingress.md
   - 多实例共享文件系统 → conditional-shared-storage.md
   - 有数据库 schema 变更 → conditional-migration.md
   - 有定时任务 → conditional-cronjob.md
7. Focus on safety, repeatability, and maintainability over sophistication.
8. Output findings with P0/P1/P2 priority and concrete action items.

## Document Structure

```text
references/
├── audit-checklist.md            # 通用部署审计清单（P0/P1/P2 分层）
├── build-tips.md                 # 通用部署建设指南
├── conditional-ingress.md        # 条件触发：前后端分离 / 外网暴露 / SSE
├── conditional-shared-storage.md # 条件触发：NAS / vePFS / 共享目录隔离
├── conditional-migration.md      # 条件触发：数据库 schema 迁移
├── conditional-cronjob.md        # 条件触发：定时任务 / 批处理
└── examples/                     # 实战示例（部署脚本、迁移、发布策略）
```

## Audit

Inspect at minimum:

- Whether builds are reproducible and artifacts are versioned (commit SHA traceable).
- Whether CI gates lint, tests, and security scans before deploy.
- Whether deployments are environment-specific but template-driven.
- Whether deploy scripts validate kubectl context to prevent misoperation.
- Whether rollout strategy, rollback path, and approval steps are defined.
- Whether secrets, config, migrations, and database changes are deployed safely.
- Whether health probes (liveness + readiness) are properly configured.
- Whether shared storage (NAS/vePFS) mounts have correct permissions and isolation.

Use the detailed checklist in [references/audit-checklist.md](references/audit-checklist.md).

## Build Tips

When the user wants guidance:

- Generate `deploy/` directory structure covering local, test, production environments.
- Prefer one standard pipeline per service type.
- Separate build, verify, package, deploy-staging, smoke-test, and promote-prod stages.
- Generate deploy assets that match the current stack and hosting target.
- Keep release mechanics understandable by developers with limited platform experience.
- Provide concrete code examples from real production projects.

Use the patterns in [references/build-tips.md](references/build-tips.md).

## Examples

| 项目 | 类型 | 关键模式 |
|------|------|---------|
| InfoAgent | 前后端 + NAS + Ingress | PR label 驱动部署、CronJob 管理、deploy-state ConfigMap |
| ChatFold-MVP | 前后端 + vePFS + Ingress | SSE Ingress 超时配置、Alembic K8s Job、context 校验 |
| nanocc | 纯后端 + vePFS + 内网 LB | 特权容器沙箱、Recreate 策略、ML Platform 模板渲染 |

## Output Requirements

For `audit`, return:

1. Current delivery flow summary.
2. P0/P1/P2 findings with specific remediation steps.
3. Missing rollback, approval, or promotion controls.
4. Conditional findings (shared storage, Ingress, migration, CronJob) when applicable.

For `build tips`, return:

1. Recommended `deploy/` directory structure with environment separation.
2. Dockerfile and K8s manifest templates.
3. Deploy script with safety checks (context validation, health verification).
4. Environment and release strategy guidance.

## Notes

- A working shell script is not the same as a compliant deployment process.
- Treat manual production changes and snowflake environments as high risk.
- Call out migration and rollback hazards explicitly.
- NAS 适合带 IP 访问的通用场景；vePFS 适合高性能计算、大文件、GPU 节点共享。
