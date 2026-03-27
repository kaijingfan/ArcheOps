# 示例：架构守护测试 — 用 AST 扫描强制执行架构决策

## 问题

团队做了明确的架构决策（删除冗余模块、确保某个核心类只有唯一定义点），但这些决策只靠文档或口头约定来维护。随着时间推移：

- 新同事不知道历史决策，重新引入已删除的模块
- 有人在另一个文件里"临时"定义了同名的类，导致运行时行为不一致
- 代码 review 偶尔漏掉这类违规，架构逐步退化

根本原因：**架构约束没有被自动化测试覆盖**，全靠人工 review 守护。

## 方案

在单元测试中用 Python `ast` 模块解析源代码，自动检查架构约束。这些测试随 CI 一起跑，任何违规立即报错。

核心思路：

1. 遍历项目源文件
2. 用 AST 解析（而非正则或 grep）检查类定义、import 语句等结构
3. 发现违规时，断言失败并给出清晰的修复指引

## 模式 1：确保某个类只有唯一定义点

场景：核心状态模型 `CanonicalTaskState` 应只在 `app/models/canonical_task_state.py` 中定义。曾有人在 `app/services/` 下定义了一个同名但字段不同的版本，导致序列化 bug。

```python
import ast
import os
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class TestSingleDefinitionGuard:
    """确保 CanonicalTaskState 只在一个模块中定义。"""

    def test_single_class_definition(self):
        """整个 app/ 目录下只允许一个 CanonicalTaskState 类定义。"""
        target_class = "CanonicalTaskState"
        definitions = []

        for root, _dirs, files in os.walk(APP_ROOT):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = Path(root) / fname
                try:
                    tree = ast.parse(fpath.read_text(encoding="utf-8"))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef) and node.name == target_class:
                        definitions.append(
                            f"{fpath.relative_to(PROJECT_ROOT)}:{node.lineno}"
                        )

        assert len(definitions) == 1, (
            f"期望只有 1 个 {target_class} 定义，实际发现 {len(definitions)} 个:\n"
            + "\n".join(f"  - {d}" for d in definitions)
            + f"\n唯一权威定义应在 app/models/ 下。"
        )
```

**关键点**：用 `ast.ClassDef` 精确匹配类定义，不会被注释中的同名文字、字符串里的类名误触发。

## 模式 2：阻止从已删除模块导入（防止退化）

场景：`state_kernel.py` 在重构中被删除，所有逻辑合并到 `canonical_task_state.py`。需要确保没人重新创建它，也没有残留的 import。

```python
class TestDeletedModuleGuard:
    """确保已删除的 state_kernel 模块不会被重新引入。"""

    def test_deleted_file_does_not_exist(self):
        """被删除的模块文件不能重新出现。"""
        deleted_path = APP_ROOT / "services" / "state_kernel.py"
        assert not deleted_path.exists(), (
            f"已删除的模块被重新引入: {deleted_path}\n"
            "该模块在重构中已合并到 app.models.canonical_task_state，"
            "请勿重新创建。"
        )

    def test_no_import_of_deleted_module(self):
        """生产代码中不能有 state_kernel 的 import 语句。"""
        banned_module = "state_kernel"
        violations = []

        for root, _dirs, files in os.walk(APP_ROOT):
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = Path(root) / fname
                source = fpath.read_text(encoding="utf-8")

                # 快速跳过：文件内容中连字符串都不包含
                if banned_module not in source:
                    continue

                try:
                    tree = ast.parse(source)
                except SyntaxError:
                    continue

                for node in ast.walk(tree):
                    if (isinstance(node, ast.ImportFrom)
                            and node.module
                            and banned_module in node.module):
                        violations.append(
                            f"{fpath.relative_to(PROJECT_ROOT)}:{node.lineno}"
                        )
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            if banned_module in alias.name:
                                violations.append(
                                    f"{fpath.relative_to(PROJECT_ROOT)}:{node.lineno}"
                                )

        assert not violations, (
            f"生产代码中仍在 import {banned_module}:\n"
            + "\n".join(f"  - {v}" for v in violations)
            + "\n请改用 app.models.canonical_task_state。"
        )
```

**关键点**：先用字符串快速过滤（性能优化），再用 AST 精确判断是否为真正的 import 语句。

## 适用场景

- 任何做过模块删除/合并重构的项目，需要防止已删除模块"复活"
- 核心模型（状态机、权限定义、配置 schema）必须只有唯一定义点的场景
- 团队有明确的架构约定但成员流动频繁，口头/文档约定容易失效
- 单体应用拆分微服务过程中，需要强制执行模块边界

## 要点

1. **测试守护比文档约定更可靠**。架构决策写在文档里会被遗忘，写在测试里会在 CI 中自动执行，违规立刻报红。
2. **AST 解析比 grep/正则更准确**。`grep "CanonicalTaskState"` 会误匹配注释和字符串字面量；`ast.ClassDef` 只匹配真正的类定义，`ast.ImportFrom` 只匹配真正的 import 语句。
3. **断言消息要包含修复指引**。不要只说"违规了"，要告诉开发者正确的做法是什么（用哪个模块替代）。
4. **成本极低**。每个守护测试通常只有 20-30 行代码，扫描几百个文件只需毫秒级时间，但能防止反复出现的架构退化。
5. **先用字符串快速过滤，再用 AST 精确判断**。避免对每个文件都做完整 AST 解析，在大型项目中显著提升测试速度。

> 参见 [audit-checklist.md](../audit-checklist.md) P2 架构守护测试。
