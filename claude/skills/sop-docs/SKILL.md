---
name: sop-docs
description: Use when the user wants to audit a project's documentation completeness or wants build tips for creating compliant documentation. Covers docs directory structure, audience-based organization, README navigation hub, onboarding docs, API docs, architecture docs, ADRs, runbooks, cooperation docs, implementation plans, naming conventions, dependency management, overlay pattern for cross-project reuse, and staleness management.
---

# SOP Docs

> Maturity: `mature` — production-oriented documentation guidance, condition modules, and worked examples are all present.

## Overview

Use this skill for documentation review and documentation construction guidance. It supports:

- `audit`: assess whether a project's documentation is sufficient for onboarding, operation, cross-team collaboration, and maintenance.
- `build tips`: propose a practical documentation structure and content plan for the current project.

All guidance is grounded in real project documentation practices from multi-person teams.

## Workflow

1. **检查文档基础设施**：`docs/` 目录是否存在、是否有 `docs/README.md` 导航、是否按受众分目录。
2. **检查 P0 文档**：README、本地启动、`.env.example`、API 文档。
3. **检查 P1 文档**：架构、onboarding、contributing、PR 规范、部署流程、docs 导航。
4. **检查 P2 文档**：ADR、Runbook、features/、standards/、cooperation/。
5. **识别条件触发项**：
   - 有对外 API / SDK / OpenAPI → 检查 [references/conditional-api-docs.md](references/conditional-api-docs.md)
   - 多角色或跨团队协作 → 检查 [references/conditional-cross-team.md](references/conditional-cross-team.md)
6. **检查文档质量**：命令可执行性、链接有效性、staleness、命名规范。
7. **根据模式输出结果**。

## Document Structure

```text
references/
├── audit-checklist.md            # 通用文档审计清单（P0/P1/P2 分层）
├── build-tips.md                 # 通用文档建设指南
├── conditional-api-docs.md       # 条件触发：API 文档 / SDK / 示例脚本
├── conditional-cross-team.md     # 条件触发：跨团队协作 / 接口契约 / ownership
└── examples/                     # 实战示例（lint、导航、CLAUDE.md、overlay）
```

## Audit

When auditing, follow this priority order:

**P0 — 文档必须存在**：

- README（项目简介、快速启动、技术栈）
- 本地开发环境搭建文档
- API 文档（自动生成优先）
- `.env.example` 或等价的配置文档

**P1 — 文档体系基线**：

- `docs/README.md` 导航入口
- `docs/` 按受众分目录（developer / workflow / operations）
- 架构文档、onboarding 文档、contributing 指南、PR 规范
- 部署流程文档
- 文档命名和组织规范
- CLAUDE.md（硬规则、工作流、常用命令、项目导航、背景）

**P2 — 成熟度提升**：

- ADR（架构决策记录）
- Runbook（故障排查手册）
- `features/` 功能实现文档
- `standards/` 可跨项目复用的通用准则
- `cooperation/` 跨团队协作文档
- Overlay 模式（项目文档引用 standards/，不重复理论）
- 历史文档标注（"历史方案" / "现行方案"）

Use [references/audit-checklist.md](references/audit-checklist.md) for the full checklist.

## Build Tips

When the user wants guidance:

- **先建结构，后填内容**：先 `mkdir -p docs/{developer,workflow,operations}` + `docs/README.md`，再逐步填充。
- **README 是前门**：项目 README 坏了，其他文档都白写。
- **docs/README.md 是导航**：按受众分类、带快速开始路径。
- **自动生成优于手动维护**：API 文档用框架生成，手写的会腐烂。
- **写给下个月加入的人**：不是写给自己。
- **Overlay 模式**：通用准则放 `standards/`，项目文档引用它而非重复内容。
- **CLAUDE.md 精简 + 链接**：硬规则和导航留在 CLAUDE.md，详细设计放 `docs/`。

Use [references/build-tips.md](references/build-tips.md) for the full guide.

## Output Requirements

For `audit`, return:

1. Documentation inventory（what exists, what's missing, organized by P0/P1/P2）.
2. Directory structure assessment（是否按受众组织、是否有导航）.
3. Staleness assessment（文档中的命令和链接是否仍然有效）.
4. A prioritized documentation backlog（P0 first）.

For `build tips`, return:

1. Recommended `docs/` directory structure for the current project.
2. `docs/README.md` navigation template.
3. Priority-ordered list of documents to create.
4. Naming convention and maintenance guidelines.

## Examples

| 示例 | 场景 |
|------|------|
| [markdown-lint-setup.md](references/examples/markdown-lint-setup.md) | 为纯文档仓库搭建 Markdown lint/format 全流程 |
| [docs-readme-bootstrap.md](references/examples/docs-readme-bootstrap.md) | 为项目建立 docs/README.md 导航入口 |
| [claude-md-slimming.md](references/examples/claude-md-slimming.md) | 把臃肿 CLAUDE.md 收敛成规则 + 导航 |

## Notes

- Documentation that nobody reads is worse than no documentation (creates false confidence).
- Prefer living documents co-located with code over standalone wikis.
- README is the front door — if it's broken, nothing else matters.
- 5 个以上文档就需要目录结构，不要平铺。
- 文档的受众比文档的类型更重要——按"谁会读"组织，而非按"这是什么"组织。
- 文档真正有用的标志不是“写了多少”，而是新人和协作者能不能靠它完成下一步。
