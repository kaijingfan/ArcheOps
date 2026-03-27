# Documentation Build Tips

> 按优先级排列：先建结构，后填内容，最后按需扩展。

---

## 1. 文档目录结构

### 推荐结构

文档超过 5 个就不要平铺。按**受众**组织目录：

```text
docs/
├── README.md           # 导航入口（必须）
├── developer/          # "我是新人，想了解项目"
│   ├── getting_started.md
│   ├── architecture.md
│   ├── local_setup.md
│   └── data_model.md
├── workflow/           # "我要贡献代码，怎么做"
│   ├── contributing.md
│   ├── pr.md
│   └── release.md
├── operations/         # "怎么部署和运维"
│   ├── deployment.md
│   └── cicd.md
├── features/           # "某个功能怎么实现的"（可选）
│   └── api/
├── standards/          # 通用准则，可跨项目复用（可选）
│   ├── gitflow.md
│   └── coding.md
└── cooperation/        # 跨团队协作（可选，多角色团队）
    ├── README.md
    └── frontend_onboarding.md
```

### 目录职责

| 目录 | 目标读者 | 使用场景 | 典型内容 |
|------|---------|---------|---------|
| `developer/` | 新成员 | 入门学习 | 架构、数据模型、环境搭建 |
| `workflow/` | 贡献者 | 协作开发 | commit 规范、PR 流程、发布 |
| `operations/` | 运维 | 部署运维 | CI/CD、部署、故障排查 |
| `features/` | 开发者 | 理解实现 | 功能细节、第三方集成 |
| `standards/` | 所有人 | 通用准则 | 分支策略、编码规范（跨项目复用） |
| `cooperation/` | 跨团队 | 协作约定 | 接口契约、协作流程、角色分工 |

### 新项目 Bootstrap

```bash
mkdir -p docs/{developer,workflow,operations}
touch docs/README.md
touch docs/developer/{getting_started,architecture,local_setup}.md
touch docs/workflow/{contributing,pr}.md
touch docs/operations/deployment.md
```

## 2. docs/README.md 导航模板

```markdown
# 项目名 文档中心

## 文档导航

### 开发者文档 (developer/)
- [getting_started.md](./developer/getting_started.md) - 10 分钟快速入门
- [architecture.md](./developer/architecture.md) - 系统架构
- [local_setup.md](./developer/local_setup.md) - 本地环境搭建
- [data_model.md](./developer/data_model.md) - 数据模型

### 工作流文档 (workflow/)
- [contributing.md](./workflow/contributing.md) - 贡献指南
- [pr.md](./workflow/pr.md) - PR 规范

### 运维文档 (operations/)
- [deployment.md](./operations/deployment.md) - 部署流程

## 快速开始

1. **新成员入门**: 阅读 [getting_started.md](./developer/getting_started.md)
2. **搭建环境**: 按 [local_setup.md](./developer/local_setup.md) 操作
3. **开始贡献**: 遵循 [contributing.md](./workflow/contributing.md)

## 维护说明

1. `developer/` 内容必须与当前代码实现一致。
2. 新增文档时同步更新本导航。
3. 历史文档显式标注"历史方案/现行方案"。

---
**文档版本**: YYYY-MM-DD
**维护者**: 团队名
```

## 3. 项目 README 模板

```markdown
# 项目名

一句话描述项目做什么。

## 快速启动

\`\`\`bash
git clone <repo-url> && cd <project>
./scripts/start-dev.sh   # 或等价的一条命令
\`\`\`

## 技术栈

- 后端：语言 + 框架
- 前端：框架（如有）
- 数据库：类型 + 版本
- 缓存：类型（如有）

## 项目结构

简要说明目录布局和关键文件。

## 文档

详细文档见 [docs/README.md](./docs/README.md)。

## 开发

本地开发环境搭建：[docs/developer/local_setup.md](./docs/developer/local_setup.md)
贡献指南：[docs/workflow/contributing.md](./docs/workflow/contributing.md)
```

## 4. 示例脚本（examples/）

文档告诉开发者"怎么用"，示例**证明**"能跑通"。`examples/` 是开源项目的标准约定——放在项目根目录，展示如何调用服务或库的核心功能，每个脚本一键可执行。

### 目录结构

```text
examples/
├── README.md                       # 示例索引：每个脚本一句话说明 + 运行方式
├── basic_search.py                 # 最简调用：一个函数、一个请求、一个结果
├── batch_predict.py                # 批量任务示例
├── stream_progress.py              # SSE 流式进度示例
├── deploy_quick_start.sh           # 一键部署示例（shell）
└── advanced/
    ├── custom_config.py            # 自定义配置示例
    └── multi_service_pipeline.sh   # 多服务串联示例（shell）
```

脚本语言按场景选择：Python（`*.py`）适合 API 调用、数据处理；Shell（`*.sh`）适合环境搭建、部署、管道编排。

### 示例脚本要求

- **一键可执行**：`python examples/basic_search.py` 或 `bash examples/deploy_quick_start.sh` 直接能跑，不需要额外配置或手动操作
- **自包含**：每个脚本是完整的可运行程序，不互相依赖
- **有注释**：关键步骤有中文或英文注释，说明"在做什么"和"为什么这样做"
- **用真实 API**：调用项目实际暴露的接口，不是伪代码
- **错误处理**：展示基本的错误处理模式，而非只有 happy path
- **零配置或最小配置**：使用默认值或环境变量，避免硬编码地址和密钥

### 示例脚本模板

```python
"""基础搜索示例 — 演示如何调用 search_papers API。

运行方式：
    python examples/basic_search.py

前置条件：
    1. 服务已启动：./deploy/local/start-local.sh
    2. （可选）设置环境变量：export API_BASE=http://localhost:8000
"""

import os
import httpx

API_BASE = os.getenv("API_BASE", "http://localhost:8000")


def main():
    # 1. 构造请求
    response = httpx.post(
        f"{API_BASE}/api/v1/search",
        json={"query": "protein folding", "limit": 5},
    )
    response.raise_for_status()

    # 2. 解析结果
    results = response.json()
    for paper in results["papers"]:
        print(f"  {paper['title']}")


if __name__ == "__main__":
    main()
```

### examples/README.md 模板

```markdown
# Examples

运行示例前，先启动服务：

\`\`\`bash
./deploy/local/start-local.sh
\`\`\`

| 示例 | 说明 | 运行方式 |
|------|------|----------|
| basic_search.py | 最简搜索调用 | `python examples/basic_search.py` |
| batch_predict.py | 批量预测任务 | `python examples/batch_predict.py` |
| stream_progress.py | SSE 流式进度 | `python examples/stream_progress.py` |
| deploy_quick_start.sh | 一键部署 | `bash examples/deploy_quick_start.sh` |
| advanced/custom_config.py | 自定义配置 | `python examples/advanced/custom_config.py` |
```

### 组织原则

- **由简到繁**：根目录放基础示例，`advanced/` 放进阶示例
- **一个脚本一个场景**：不要把所有示例塞进一个文件
- **命名即说明**：文件名体现功能（`basic_search.py`），不用 `example1.py`
- **与文档联动**：API 文档中引用对应的 example 脚本，example 脚本头部注释指向相关文档

## 5. CLAUDE.md（AI 开发代理配置）

CLAUDE.md 是 AI 开发代理（如 Claude Code）的"入职手册"。它不是项目文档的替代品，而是告诉 AI：在这个项目里，什么必须做、什么不能做、从哪里找信息。

### 核心原则

- **硬规则优先**：CLAUDE.md 首要职责是列出不可违反的编码约定，而非介绍项目背景
- **精简 + 链接**：详细设计放 `docs/`，CLAUDE.md 只保留约束摘要和入口链接
- **可执行命令**：列出的每个命令都应该能直接复制运行
- **声明优先级**：明确当 CLAUDE.md 与历史文档冲突时以谁为准

### 推荐结构

```markdown
# CLAUDE.md — 项目名

本文件用于约束本项目中的开发代理和协作开发者。

优先级说明：
- 本文件优先描述必须遵守的开发规则
- 详细设计、背景说明、功能文档放在 `docs/`
- 当本文件与历史说明冲突时，以当前代码实现和 `docs/developer/` 下现行文档为准

## 1. 硬规则

### 1.1 基本约束
- 不要修改与当前任务无关的逻辑、文案、样式或测试
- 修改现有行为时，先确认当前代码路径

### 1.2 [语言名]
- 导入规范（如：除非必须相对导入，否则都使用绝对导入；import 放在文件顶部，不使用 lazy import）
- 类型标注要求
- I/O 模式（如：async/await）
- 日志规范（如：使用 logging，不用 print）
- 提交前 lint 命令

### 1.3 [前端/其他模块]
- 命名格式
- 不允许的泛化命名

### 1.4 测试
| 层级 | 工具 | 目录 | 适用场景 |
|------|------|------|----------|
| L1 | ... | ... | 纯函数、状态逻辑 |
| L2 | ... | ... | 组件渲染、Hook |
| L3 | ... | ... | E2E（mock backend） |
| L4 | ... | ... | Smoke（真实后端） |

### 1.5 Commit message
- 格式、语言、类型列表、长度限制

## 2. 工作流

### 2.1 改代码前
- 先读相关实现，不要只读文档
- 确认真实调用链和测试覆盖点

### 2.2 改代码时
- 保持改动聚焦
- 共享逻辑抽到公共 helper

### 2.3 改代码后
- 运行相关测试
- 提交前 lint
- 同步更新 docs/

## 3. 常用命令
\`\`\`bash
# 全量服务
./deploy/local/deploy.sh

# 后端
cd backend && uv sync
uv run pytest
uv run ruff check . && uv run ruff format .

# 前端
cd web && npm install
npm run dev
npm run test:unit
npm run test:e2e
\`\`\`

## 4. 项目结构
\`\`\`text
项目名/
├── backend/    # 后端
├── web/        # 前端
├── deploy/     # 部署配置
└── docs/       # 项目文档
\`\`\`

关键目录说明（只列关键的，不要穷举）。

## 5. 关键入口文档

| 主题 | 文档 |
|------|------|
| 架构与组件 | `docs/developer/architecture.md` |
| 数据模型 | `docs/developer/data_model.md` |
| API 参考 | `docs/developer/api_reference.md` |
| 贡献指南 | `docs/workflow/contributing.md` |
| 文档总索引 | `docs/README.md` |

## 6. 背景
一段话：项目做什么、核心技术栈、关键特性。
```

### 反模式

| 反模式 | 正确做法 |
|--------|---------|
| 把完整架构设计写进 CLAUDE.md | 写一句摘要 + 链接到 `docs/developer/architecture.md` |
| 列出所有 API 端点 | 指向自动生成的 API 文档 |
| 写了 200+ 行还在加内容 | 拆分：硬规则留 CLAUDE.md，其余移到 `docs/` |
| 只写"请遵守代码规范"泛泛之词 | 写具体规则：`只使用绝对导入`、`组件命名格式 <Domain><Role><Kind>` |
| 没有优先级声明 | 开头声明：本文件 vs `docs/` vs 代码，冲突时谁赢 |
| 把临时调试笔记写进来 | CLAUDE.md 是稳定约定，不是 scratchpad |

### 子模块 CLAUDE.md

当项目包含独立子模块（vendored 依赖、独立 SDK）时，子模块可以有自己的 CLAUDE.md：

```text
project/
├── CLAUDE.md                    # 项目主 CLAUDE.md
├── backend/
│   └── vendor/
│       └── some-sdk/
│           └── CLAUDE.md        # 子模块独立约定
└── ...
```

子模块 CLAUDE.md 只写该模块特有的约定（技术栈、API、测试方式），不重复主 CLAUDE.md 的通用规则。

### Worktree / 分支专用 CLAUDE.md

长期 feature 分支或 git worktree 可以使用精简版 CLAUDE.md，聚焦当前工作上下文：

- 只保留项目结构、常用命令、编码规则
- 去掉与当前分支无关的详细规则
- 用英文写（方便国际化团队协作）

## 6. API 文档

- **优先自动生成**：FastAPI 自带 `/docs`，Express 用 swagger-jsdoc，Go 用 swag
- 手动维护的 API 文档**一定会腐烂**——自动生成 + 人工补充描述
- 每个端点应有：功能描述、请求/响应示例、错误码说明

## 7. 文档命名规范

```text
文件命名：lowercase_with_underscores.md
  ✅ getting_started.md
  ✅ local_setup.md
  ✅ data_model.md
  ❌ GettingStarted.md
  ❌ GETTING-STARTED.md

目录命名：lowercase/
  ✅ developer/
  ✅ workflow/
  ❌ Developer/
```

## 8. 文档依赖管理

```text
standards/          (基础层 — 通用准则，完全独立)
    ↑ 引用
    ├── developer/  (入门文档)
    ├── workflow/   (流程文档)
    ├── operations/ (运维文档)
    └── features/   (功能文档)
```

原则：

- **`standards/` 完全独立**：不引用项目特定文档，可直接复制到其他项目
- **其他目录可引用 `standards/`**：如 `workflow/release.md` 引用 `standards/gitflow.md`
- **避免循环依赖**：不要 `developer/` ↔ `workflow/` 互相引用
- **平级目录谨慎引用**：优先引用 `standards/`

## 9. Overlay 模式

当组织有多个项目时，通用理论放 `standards/`，项目文档只写项目特定的实施细节：

```markdown
# 本项目发布流程

> 📍 分支策略：本项目遵循 [GitLab Flow](../standards/gitflow.md)
> 📍 CI/CD 模式：本项目采用 [PR Label 驱动部署](../standards/cicd.md)

## 具体操作步骤
（只写本项目特定的命令和配置，不重复 standards/ 中的理论）
```

效果：减少 ~40% 文档冗余，理论统一维护，新项目直接复制 `standards/`。

## 10. 跨团队协作文档 (cooperation/)

多角色团队（前端 + 后端、算法 + 工程）需要：

```markdown
# 前后端协作文档

## 团队角色
| 角色 | 职责 | 技术栈 |
|------|------|--------|
| 后端 | API、数据模型、集成 | Python, FastAPI |
| 前端 | UI、交互、状态管理 | React, Next.js |

## 核心原则
1. **API 先行**: 先定义接口契约，再各自实现
2. **Mock 优先**: 前端用 Mock 数据独立开发
3. **增量联调**: 模块完成后立即联调
4. **文档驱动**: 接口变更必须更新文档
```

注意：`cooperation/` 中的文档会快速过时。标注历史/现行状态：

```markdown
> ⚠️ 状态说明（2026-03-17）
> 本文档部分内容为历史方案。现行实现请参考：
> - [developer/architecture.md](../developer/architecture.md)
> - [developer/data_model.md](../developer/data_model.md)
```

## 11. ADR（Architecture Decision Record）

关键技术选型用 ADR 记录：

```markdown
# ADR-001: 选择 PostgreSQL 而非 MongoDB

## 状态
已采纳

## 背景
项目需要关系型查询和事务支持...

## 决定
使用 PostgreSQL 16。

## 后果
- 正面：事务安全、成熟的 migration 工具
- 负面：schema 变更需要 migration
```

## 12. Runbook（故障排查手册）

```markdown
# Runbook: 数据库连接池耗尽

## 症状
API 返回 500，日志中出现 "connection pool exhausted"

## 排查步骤
1. 检查当前连接数：`SELECT count(*) FROM pg_stat_activity;`
2. 检查长事务：`SELECT * FROM pg_stat_activity WHERE state = 'active' ORDER BY query_start;`

## 修复
1. 临时：重启服务释放连接
2. 根因：检查未关闭的 session 或缺少连接池配置
```

## 13. 文档质量自动化

手动 review 抓不住格式问题。用工具守住底线：

### Markdown Lint（推荐所有项目）

```bash
# 安装 pre-commit hook
pip install pre-commit && pre-commit install

# 手动检查
npx markdownlint-cli2 "**/*.md"

# 自动修复（空行、缩进等）
npx markdownlint-cli2 --fix "**/*.md"
```

配置要点：

- `.markdownlint.yaml` 定义规则 — 先跑一遍再决定关哪些，不要为了零报错全关
- `.markdownlintignore` 排除生成文件、workspace 目录
- CI 用 `DavidAnson/markdownlint-cli2-action` 做门禁

### 实施顺序

1. **先配规则**：根据项目风格关闭不适用的规则（如长行 MD013、紧凑表格 MD060）
2. **再自动修复**：`--fix` 处理空行、缩进等机械问题
3. **手动收尾**：代码块加语言标注（需判断内容类型）、标题层级调整
4. **最后加门禁**：pre-commit hook + CI workflow

详见 [examples/markdown-lint-setup.md](examples/markdown-lint-setup.md)。

## 14. 文档维护原则

- **Docs-as-code**：文档和代码同仓库，通过 PR review
- **不写不维护的文档**：写了就要有人负责更新
- **命令可执行**：文档中的每个命令都应该能直接复制执行
- **写给下一个人**：不是写给自己，是写给下个月加入的同事
- **新增文档必须更新 `docs/README.md` 导航**
- **历史文档标注状态**：不删除但标注"历史方案"，避免误导
- **标注更新日期和维护者**：每篇文档底部
