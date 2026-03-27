# Progress

## 2026-03-27: 完成 skill 成熟度收口与制度化

- **Task**: 统一补强 `sop-monitor` / `sop-deploy` / `sop-docs`，并建立正式成熟度判定标准
- **Changes**:
  - 为 `sop-monitor` 新增 2 个实战示例：队列积压 runbook、GPU pipeline observability
  - 将 `sop-monitor` / `sop-deploy` / `sop-docs` 全部升级为 `mature`
  - 新增 `MATURITY_RUBRIC.md`，定义 `draft` / `mature` 的升级标准
  - 强化 `scripts/validate_skills.py`：
    - 校验 `SKILL.md` 的核心章节存在
    - `mature` skill 至少需要 2 个 examples
    - `mature` skill 至少需要 1 个 `conditional-*` 或 `stack-*` 模块
  - 将成熟度规则接入 `README.md`、`CLAUDE.md`、`INSTALL.md`
- **Decisions**:
  - 成熟度升级不再只靠人工判断，而是以 rubric + validation 为准
  - 先采用保守门槛，宁可少标 `mature`，也不提前升级
- **Outcome**:
  - 5 个核心 skill 当前全部达到 `mature`
  - 仓库形成了“结构校验 + 成熟度规则 + 入口文档同步”的闭环
- **Lessons**:
  - 先补 installation / validation，再补内容，再做 maturity 制度化，会比一开始就定义死规则更稳

## 2026-03-27: 跑通本地 pre-commit 门禁

- **Task**: 验证本地 `pre-commit` 是否能在当前仓库真实运行，而不只是文档里声明存在
- **Changes**:
  - 安装 `pre-commit`
  - 初始化本地 git 元数据，满足 hook 运行前提
  - 运行 `python3 -m pre_commit run --all-files`
  - 修复 `sop-test/references/examples/state-machine-testing.md` 中 10 处 markdownlint 标题问题
- **Outcome**:
  - 本地 pre-commit 全量检查已通过
  - 仓库从“可声明有门禁”提升为“本机实际跑通过门禁”

## 2026-03-27: 完成 Git 初始化、首个 commit、tag 与 GitHub 推送

- **Task**: 将本地整理后的仓库变成真正可发布的 Git 仓库，并推送到 GitHub
- **Changes**:
  - 初始化本地 git 仓库
  - 创建首个提交：`2a73baf chore: establish ArcheOps mature skill baseline`
  - 创建首版 tag：`v0.1.0`
  - 配置远程仓库并推送 `main` 与 `v0.1.0`
- **Outcome**:
  - `kaijingfan/ArcheOps` 已在 GitHub 上具备可访问的 `main` 分支和 `v0.1.0` tag
  - 本地 `main` 已正确跟踪 `origin/main`
- **Notes**:
  - 当前 token 可用于 git push，但不足以通过 GitHub API 更新仓库 metadata 或创建 release

## 2026-03-17: 完善 sop-build-service skill — 基于 InfoAgent 重构经验

- **Task**: 完善 build service skill
- **Worktree**: ws/sop-build-service
- **Changes**:
  - 重写 `audit-checklist.md`：从 5 个大类扩展到 9 个大类，每类包含具体的 checkbox 检查项，增加 AI/Science 特有检查
  - 重写 `build-tips.md`：增加具体目录结构、代码示例、多副本安全对照表、数据设计策略、日志规范
  - 重写 `SKILL.md`：完善 workflow 为 7 步、增加 examples 引用表、细化 audit 和 build tips 的检查维度
  - 新增 `references/examples/` 目录，包含 7 个基于 InfoAgent 真实重构经验的示例：
    - module-reorganization.md — 从平铺到 core/features 分层
    - multi-replica-cache.md — SimpleCache → Redis
    - storage-architecture.md — 全量入库 → 混合存储
    - config-management.md — 硬编码 → Pydantic Settings
    - fetcher-abstraction.md — 外部依赖 I/O 抽象
    - logging-monitoring-separation.md — 日志与 APM 解耦
    - redis-key-prefix.md — Redis multi-DB → Key Prefix
    - graceful-shutdown.md — 优雅关闭与任务清理
- **Decisions**: 示例全部基于 InfoAgent 真实 commit history 提取，包含重构前后对比和具体代码，而非模板化建议
- **Lessons**: 从 322 条 commit 中提炼出 8 个最有代表性的重构模式，覆盖了算法团队转生产最常见的工程短板

## 2026-03-17: 基于 ChatFold-MVP (831 commits) 比对完善 sop-build-service

- **Task**: 分析 ChatFold-MVP commit history，与现有 SOP 比对并补充
- **Worktree**: ws/sop-build-service
- **Changes**:
  - audit-checklist 从 9 类扩展到 13 类，新增：并发控制与分布式锁、实时流式通信、服务接口抽象、代码命名纪律
  - build-tips 从 9 节扩展到 14 节，新增：并发控制、SSE 流式通信、Protocol-based DI、命名纪律、资源隔离
  - 新增 6 个基于 ChatFold-MVP 的示例：
    - concurrency-hardening.md — Lua CAS 锁、leader election、任务限制
    - sse-streaming-resilience.md — SSE 心跳保活、防双流、断连恢复
    - protocol-based-di.md — 消除 31 个 if/else 分支
    - three-layer-storage.md — Memory/Redis/MySQL 一致性
    - codebase-rename.md — 全局命名重构 Job→Task
    - resource-isolation.md — 用户资源隔离与所有权校验
  - SKILL.md workflow 从 7 步扩展到 10 步，examples 表按项目分组
- **Decisions**: ChatFold-MVP 是全栈实时服务，补充了 InfoAgent 未覆盖的并发、流式、安全维度
- **Lessons**: 两个项目互补 — InfoAgent 偏数据/存储重构，ChatFold-MVP 偏并发/实时/安全，合在一起基本覆盖了后端服务工程化的所有维度
