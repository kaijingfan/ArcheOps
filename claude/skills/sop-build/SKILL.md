---
name: sop-build
description: Use when the user wants to audit an existing backend or web service for engineering compliance, or wants concrete build tips for creating a production-grade service. Covers security, error handling, data design, API design, logging, configuration, code organization, and operational readiness. Includes priority-tiered checklists (P0/P1/P2) and real-world refactoring examples. Tech-stack specific checks (FastAPI, K8s, Redis) and conditional checks (SSE, concurrency) are modular add-ons.
---

# SOP Build Service

> Maturity: `mature` — production-oriented checklist, conditional modules, and worked examples are all present.

## Overview

Use this skill for service architecture review and service construction guidance. It supports two modes:

- `audit`: assess an existing service against production-readiness and organizational compliance.
- `build tips`: propose a compliant service structure and implementation guidance for the current stack.

All guidance is grounded in real production refactoring experience. Checklists are priority-tiered (P0 → P1 → P2) so teams know what to fix first.

## Workflow

1. **识别技术栈和服务边界**：检查 repo 的语言、框架、部署方式。
2. **P0 安全与可用性扫描**：秘钥硬编码、认证覆盖、输入校验、错误处理、备份。
3. **P1 工程基线检查**：代码组织、配置管理、API 设计、数据库、日志、依赖管理、运维。
4. **识别条件触发项**：
   - 多副本？→ 检查 [stack-fastapi-nextjs.md](references/stack-fastapi-nextjs.md) 多副本安全部分
   - 实时推送？→ 检查 [conditional-sse.md](references/conditional-sse.md)
   - 分布式锁/任务队列？→ 检查 [conditional-concurrency.md](references/conditional-concurrency.md)
   - 使用 SQLite 线上存储？→ 检查 [conditional-sqlite.md](references/conditional-sqlite.md)
   - AI/Science 服务？→ 检查 P2 AI/Science 部分
5. **根据模式输出结果**。

## Document Structure

```text
references/
├── audit-checklist.md          # 通用审计清单（P0/P1/P2 分层）
├── build-tips.md               # 通用建设指南
├── stack-fastapi-nextjs.md     # 技术栈特定：FastAPI + Next.js + K8s + Redis
├── conditional-sse.md          # 条件触发：SSE/WebSocket
├── conditional-concurrency.md  # 条件触发：分布式并发控制
├── conditional-sqlite.md       # 条件触发：SQLite 线上使用
└── examples/                   # 实战示例（重构前后对比 + 代码）
```

## Audit

When auditing, follow this priority order:

**P0 — 上线门槛**（不满足就不该上线）：

- 安全基础：秘钥外置、认证覆盖、输入校验、资源隔离、CORS、错误脱敏
- 数据安全：备份、migration、敏感数据加密
- 基础可用性：健康检查、容器构建、非生产环境

**P1 — 工程基线**（上线后尽快补齐）：

- 代码组织、配置管理、API 设计（幂等、版本、文档、限流）
- 数据库（连接池、索引、N+1）、日志、外部依赖、运维、命名纪律

**P2 — 成熟度提升**（按需引入）：

- 多副本安全、服务接口抽象、条件触发检查、AI/Science 特有

Use [references/audit-checklist.md](references/audit-checklist.md) for the full checklist.

## Build Tips

When the user wants build guidance:

- Start from the current stack if one already exists.
- **先满足上线底线**（§1），再补工程基线（§2-10），最后按需引入条件项。
- Reference concrete examples when applicable.
- 如果用户明确了技术栈（如 FastAPI + Next.js），补充 [stack-fastapi-nextjs.md](references/stack-fastapi-nextjs.md) 的建议。

Use [references/build-tips.md](references/build-tips.md) for the full guide.

## Output Requirements

For `audit`, return:

1. A short service summary (stack, scale, deployment model).
2. Findings ordered by priority tier (P0 first), with file references when possible.
3. Open questions or assumptions.
4. A remediation plan: P0 items first, then P1, then P2.

For `build tips`, return:

1. Recommended service shape for the current repo.
2. Implementation tips grouped by priority: must-have → baseline → advanced.
3. Relevant examples from [references/examples/](references/examples/).
4. Applicable conditional checks based on service characteristics.

## Reference Examples

### 代码组织与数据架构

| Example | Covers |
|---------|--------|
| [module-reorganization.md](references/examples/module-reorganization.md) | 从平铺结构到分层架构 |
| [storage-architecture.md](references/examples/storage-architecture.md) | 全量入库 → 混合存储 |
| [three-layer-storage.md](references/examples/three-layer-storage.md) | Memory/Redis/DB 多层存储一致性 |
| [config-management.md](references/examples/config-management.md) | 硬编码 → 类型安全集中配置 |
| [fetcher-abstraction.md](references/examples/fetcher-abstraction.md) | 外部依赖 I/O 抽象与 fallback |

### 多副本与运行时安全

| Example | Covers |
|---------|--------|
| [multi-replica-cache.md](references/examples/multi-replica-cache.md) | 进程内缓存 → 分布式缓存 |
| [redis-key-prefix.md](references/examples/redis-key-prefix.md) | Redis multi-DB → 单 DB + Key Prefix |
| [concurrency-hardening.md](references/examples/concurrency-hardening.md) | 分布式锁 CAS、leader election、任务限制 |
| [graceful-shutdown.md](references/examples/graceful-shutdown.md) | 优雅关闭与任务清理 |
| [sse-streaming-resilience.md](references/examples/sse-streaming-resilience.md) | SSE 心跳保活、防双流、断连恢复 |

### 工程纪律与安全

| Example | Covers |
|---------|--------|
| [protocol-based-di.md](references/examples/protocol-based-di.md) | 消除 if/else 存储分支 |
| [logging-monitoring-separation.md](references/examples/logging-monitoring-separation.md) | 日志与 APM 监控解耦 |
| [codebase-rename.md](references/examples/codebase-rename.md) | 全局命名重构 |
| [resource-isolation.md](references/examples/resource-isolation.md) | 用户资源隔离 |

## Notes

- Do not assume Kubernetes deployment is safe just because manifests exist.
- Treat shared mutable state, ad hoc scripts, and direct production DB writes as risks until proven otherwise.
- Prefer practical recommendations the current team can maintain.
- Always prioritize P0 findings — a service with perfect architecture but hardcoded secrets is not production-ready.
