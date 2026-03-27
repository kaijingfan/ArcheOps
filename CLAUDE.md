# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

这是一个**纯文档仓库**——没有可执行代码、没有构建系统、没有服务级测试。仓库包含一组结构化的 AI skills，用于审计和指导生产级 Web 服务的工程化建设。目标用户是生产经验有限的团队（尤其是 AI for Science 团队）。

## 仓库结构

```text
claude/skills/
  sop-build/    # 服务架构与工程化建设
  sop-test/     # 测试体系建设
  sop-monitor/  # 监控与可观测性建设
  sop-deploy/   # CI/CD 与部署规范建设
  sop-docs/             # 项目文档规范建设
```

每个 skill 目录结构一致：

- `SKILL.md` — skill 定义（名称、描述、工作流、输出要求）
- `references/audit-checklist.md` — 结构化审计检查清单
- `references/build-tips.md` — 建设实操建议
- `references/examples/` — 实战示例（可选，sop-build 有 14 个，sop-test 有 9 个）
- `references/stack-*.md` — 技术栈特定检查（可选，条件触发）
- `references/conditional-*.md` — 场景特定检查（可选，条件触发）

## 核心约定

- **双模式 skill**：每个 skill 都同时支持 `audit`（对已有服务的结构化审计）和 `build tips`（对新建/改进服务的可落地建议）。
- **P0/P1/P2 分层**：审计清单和建设指南按优先级分层（P0 上线门槛 → P1 工程基线 → P2 成熟度提升）。
- **条件触发**：技术栈特定（K8s、Redis）和场景特定（SSE、分布式锁）的检查项单独模块化，不混入通用清单。
- **非服务仓库**：不要把本仓库当作可上线 Web 服务审计；它是 skill 资产仓库。
- **轻量验证而非服务构建**：这里没有运行时构建，但有内容校验、Markdown/YAML lint 和 skill 结构校验。

## 编辑规范

- 审计清单要具体、结构化（checkbox、分类、具体检查项），避免泛泛而谈。
- Build tips 要贴近实际，对小团队友好，不要给模板化空话。
- 五个 skill 目录之间保持一致性（相同的文件命名、SKILL.md 中相同的章节结构）。
- 输出应强调"组织合规"和"可持续维护"，而不是只关注功能能跑。
- 代码示例可以用特定语言，但模式描述应尽量技术栈中立。
- 修改 skill 目录结构后，运行 `python3 scripts/validate_skills.py`。
- 新增或更新安装方式时，同步维护 `INSTALL.md`。
- 变更 skill 成熟度前，先对照 `MATURITY_RUBRIC.md`，不要只凭主观判断升级到 `mature`。
