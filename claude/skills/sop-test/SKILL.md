---
name: sop-test
description: Use when the user wants to audit an existing service's testing strategy for compliance and coverage, or wants concrete build tips for creating a production-grade test suite. Covers unit, integration, API, E2E, fixture quality, mock boundaries, CI gates, and AI-service evaluation patterns. Includes priority-tiered checklists (P0/P1/P2) and real-world test examples. Tech-stack specific checks (FastAPI+pytest, Next.js+Vitest+Playwright) and conditional checks (SSE, concurrency) are modular add-ons.
---

# SOP Test

> Maturity: `mature` — production-oriented testing checklist, stack modules, and worked examples are available.

## Overview

Use this skill for test strategy review and test construction guidance. It supports two modes:

- `audit`: assess an existing service's test suite against production-readiness and organizational compliance.
- `build tips`: propose a compliant test structure and implementation guidance for the current stack.

All guidance is grounded in real production testing experience. Checklists are priority-tiered (P0 → P1 → P2) so teams know what to fix first.

## Workflow

1. **识别技术栈和测试工具**：检查 repo 的语言、框架、测试框架（pytest / Vitest / Playwright）、CI 配置。
2. **P0 测试门槛扫描**：核心逻辑测试、认证测试、API 错误覆盖、输入校验、环境可复现。
3. **P1 工程基线检查**：集成测试、Fixture 质量、Mock 边界、负面路径、CI 门禁、覆盖率。
4. **识别条件触发项**：
   - 实时推送？→ 检查 [conditional-sse.md](references/conditional-sse.md)
   - 分布式锁/并发？→ 检查 [conditional-concurrency.md](references/conditional-concurrency.md)
   - FastAPI + Next.js？→ 检查 [stack-fastapi-nextjs.md](references/stack-fastapi-nextjs.md)
   - AI/Science 服务？→ 检查 P2 AI/Science 部分
5. **根据模式输出结果**。

## Document Structure

```text
references/
├── audit-checklist.md          # 通用测试审计清单（P0/P1/P2 分层）
├── build-tips.md               # 通用测试建设指南
├── stack-fastapi-nextjs.md     # 技术栈特定：pytest + Vitest + Playwright
├── conditional-sse.md          # 条件触发：SSE/流式通信测试
├── conditional-concurrency.md  # 条件触发：并发/分布式锁测试
└── examples/                   # 实战示例（测试模式 + 代码）
```

## Audit

When auditing, follow this priority order:

**P0 — 上线门槛**（不满足就不该上线）：

- 核心逻辑测试：关键业务路径有单元测试、边界值覆盖
- 认证与权限：登录、token 校验、角色隔离有测试保护
- API 错误覆盖：4xx/5xx 路径有测试、错误响应格式一致
- 输入校验：必填字段、类型异常、越界值有测试拦截
- 环境可复现：新开发者 clone 后能一键跑通全部测试
- 数据安全：敏感数据不出现在测试日志、fixture 不含真实用户数据

**P1 — 工程基线**（上线后尽快补齐）：

- 集成测试：数据库访问、外部 API 调用、消息队列有集成级覆盖
- Fixture 质量：conftest 分层清晰、fixture 可组合、无全局副作用
- Mock 边界：只 mock 外部依赖，不 mock 被测逻辑本身
- 负面路径：超时、断连、并发冲突、资源耗尽有测试
- 测试组织：命名规范、目录结构与源码对齐、测试可独立运行
- CI 门禁：PR 必须通过测试才能合并、失败阻断部署
- 覆盖率：核心模块覆盖率有底线、覆盖率趋势可追踪

**P2 — 成熟度提升**（按需引入）：

- 架构守护测试：AST 解析强制模块依赖规则
- 性能基线：关键路径有响应时间断言、防止性能回退
- 契约测试：前后端接口契约自动校验
- Flaky 治理：隔离不稳定测试、有重试策略和根因追踪
- 跨浏览器 E2E：多浏览器 / 多设备 E2E 覆盖
- AI/Science 评估：模型输出有 golden set 评估、指标有回归检测

Use [references/audit-checklist.md](references/audit-checklist.md) for the full checklist.

## Build Tips

When the user wants build guidance:

- Start from the current stack if one already exists.
- **先满足上线底线**（P0），再补工程基线（P1），最后按需引入条件项。
- Reference concrete examples when applicable.
- 如果用户明确了技术栈（如 FastAPI + Next.js），补充 [stack-fastapi-nextjs.md](references/stack-fastapi-nextjs.md) 的建议。

Use [references/build-tips.md](references/build-tips.md) for the full guide.

## Output Requirements

For `audit`, return:

1. A short service summary (stack, test framework, CI model).
2. Findings ordered by priority tier (P0 first), with file references when possible.
3. Open questions or assumptions.
4. A remediation plan: P0 items first, then P1, then P2.

For `build tips`, return:

1. Recommended test layers for the current service.
2. Implementation tips grouped by priority: must-have → baseline → advanced.
3. Relevant examples from [references/examples/](references/examples/).
4. Applicable conditional checks based on service characteristics.

## Reference Examples

### 测试基础设施

| Example | Covers |
|---------|--------|
| [fixture-hierarchy.md](references/examples/fixture-hierarchy.md) | pytest conftest 分层设计与 DI 覆盖 |
| [sdk-stubs-for-isolation.md](references/examples/sdk-stubs-for-isolation.md) | 轻量 stub 注入隔离外部 SDK 依赖 |
| [e2e-environment-isolation.md](references/examples/e2e-environment-isolation.md) | Playwright 环境变量切换与双服务编排 |

### 领域逻辑测试

| Example | Covers |
|---------|--------|
| [state-machine-testing.md](references/examples/state-machine-testing.md) | 状态机不可变性、转换、幂等性测试 |
| [dag-executor-testing.md](references/examples/dag-executor-testing.md) | 异步 DAG 工作流执行与状态恢复测试 |
| [architecture-guard-tests.md](references/examples/architecture-guard-tests.md) | AST 解析强制架构约束 |

### 并发与流式

| Example | Covers |
|---------|--------|
| [concurrency-testing.md](references/examples/concurrency-testing.md) | CAS 锁、leader election、async race 测试 |
| [sse-connection-testing.md](references/examples/sse-connection-testing.md) | 前端 SSE 连接幂等、引用计数、cursor 测试 |

### 可观测性测试

| Example | Covers |
|---------|--------|
| [monitoring-test-patterns.md](references/examples/monitoring-test-patterns.md) | APM/指标测试与手动验证指南模式 |

## Notes

- Do not equate high test count with good coverage — focus on risk-aligned coverage.
- Treat missing authentication tests and absent CI gates as P0 risks until proven otherwise.
- Prefer practical test recommendations the current team can maintain.
- Always prioritize P0 findings — a service with elegant test architecture but no auth test coverage is not production-ready.
