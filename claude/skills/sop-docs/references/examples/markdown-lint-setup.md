# 实战：为纯文档仓库搭建 Markdown Lint/Format

## 场景

一个 AI skills 文档仓库，60+ 个 Markdown 文件，没有任何自动化检查。多人协作后出现：

- 代码块不标语言 → 渲染无高亮，AI 工具无法识别语言
- 列表前后缺空行 → 部分渲染器解析错误
- 标题层级跳跃（h1 直接到 h3）→ 导航和无障碍破损
- 表格格式不一致 → review 时 diff 噪音大

首次运行 markdownlint：**223 个错误**。

## 方案选择

| 工具 | 定位 | 适用场景 |
|------|------|---------|
| markdownlint-cli2 | 规则检查 + 部分自动修复 | 纯文档仓库、CI 集成 |
| Prettier | 格式化（含 Markdown 支持） | 前端项目已有 Prettier 的场景 |
| remark-lint | 可编程的 Markdown 处理管线 | 需要自定义转换的场景 |

**选择 markdownlint-cli2**：规则丰富、支持 `--fix` 自动修复、pre-commit 和 GitHub Actions 都有官方集成，对纯文档仓库最直接。

## 实施步骤

### 1. 配置 markdownlint 规则

创建 `.markdownlint.yaml`，根据项目实际情况调整规则：

```yaml
default: true

# 允许长行 — 文档散文和表格经常超 80 字符
MD013: false

# 允许多个 H1 — 某些文件用 H1 做大章节标题
MD025: false

# 允许 inline HTML
MD033: false

# 允许同级重复标题（如多个 "P0" 标题）
MD024:
  siblings_only: true

# 允许标题末尾标点（中文标点常见）
MD026: false

# 允许有序列表用实际数字（1. 2. 3.）
MD029:
  style: ordered

# 允许紧凑表格样式（pipe 旁不要求空格）
MD060: false
```

**关键原则**：先跑一遍 lint 看报告，**只关掉确实不适合项目的规则**，不要为了零报错把所有规则都关了。

### 2. 配置忽略文件

创建 `.markdownlintignore`，排除不需要检查的目录：

```text
.ws/
local-workspace/
testdata/
node_modules/
```

### 3. 自动修复存量问题

```bash
npx markdownlint-cli2 --fix "**/*.md"
```

markdownlint 可自动修复的问题：

- MD031/MD032 — 代码块和列表前后补空行
- MD022 — 标题前后补空行
- MD010 — tab 转空格

**不能自动修复的问题**（需手动处理）：

- MD040 — 代码块缺语言标注（需判断内容是 `python`、`yaml`、`text` 等）
- MD001 — 标题层级跳跃（需理解文档结构）

### 4. 配置 pre-commit hook

`.pre-commit-config.yaml`：

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
        args: [--maxkb=1000]
      - id: check-merge-conflict

  - repo: https://github.com/DavidAnson/markdownlint-cli2
    rev: v0.17.2
    hooks:
      - id: markdownlint-cli2
```

启用：

```bash
pip install pre-commit
pre-commit install
```

### 5. 配置 CI 检查

`.github/workflows/lint.yml`：

```yaml
name: Lint & Format Check

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

jobs:
  docs:
    name: Markdown & YAML
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Lint Markdown
        uses: DavidAnson/markdownlint-cli2-action@v19
        with:
          globs: "**/*.md"

      - name: Validate YAML
        run: |
          pip install yamllint
          yamllint -d relaxed .
```

## 修复策略

存量 223 个错误的处理过程：

| 步骤 | 手段 | 解决的错误 |
|------|------|-----------|
| 调整规则配置 | 关闭 MD060、调整 MD029 | -98（表格样式 + 有序列表） |
| 添加 .markdownlintignore | 排除 .ws/ 等目录 | 去除重复计数 |
| `--fix` 自动修复 | blanks-around-lists/fences/headings | -53（空行问题） |
| 手动修复 | 代码块加语言标注、标题层级 | -28（MD040 + MD001） |
| **最终** | | **0 error** |

**经验**：不要逐个修文件。先调规则 → 再自动修复 → 最后手动处理剩余。

## 常见代码块语言标注

纯文档仓库中，很多代码块不是编程语言，需要用 `text` 兜底：

| 内容类型 | 标注 |
|---------|------|
| 目录树 | `text` |
| 流程图/序列图 | `text` |
| 命令行输出 | `text` |
| 配置文件 | `yaml` / `json` / `toml` |
| Shell 命令 | `bash` |
| 模板/示例 | `markdown` |

## 从有代码的项目迁移

如果源项目（如 ChatFold-MVP）已有 Prettier/ESLint 等工具但未覆盖 Markdown：

1. **迁移通用 hooks**：`trailing-whitespace`、`end-of-file-fixer`、`check-yaml` 等直接复用
2. **不迁移代码相关工具**：Ruff、ESLint、Prettier（除非目标仓库有对应代码）
3. **新增 markdownlint**：源项目没有的，按需为纯文档仓库新增
4. **CI workflow 简化**：纯文档仓库不需要 frontend/backend job 分拆，一个 `docs` job 即可
