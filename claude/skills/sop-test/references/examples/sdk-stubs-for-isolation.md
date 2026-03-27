# 示例：SDK Stub 隔离 — 轻量 Dataclass 替代重量级依赖

## 问题

测试依赖外部 SDK（如 LLM SDK、云服务 SDK），但 CI 环境可能没有安装这些 SDK——原因包括私有包、大型依赖、许可证限制等。

直接用 `MagicMock` 替代整个模块看似简单，但会导致关键问题：

```python
# 业务代码中的类型判断
if isinstance(block, TextBlock):
    return block.text
elif isinstance(block, ToolUseBlock):
    return handle_tool(block)

# MagicMock 替代后，isinstance() 永远返回 False
# 所有分支都走不进去，测试静默通过但覆盖无效
```

问题：

- `MagicMock` 对象无法通过 `isinstance()` 检查，导致类型分派逻辑失效
- 安装真实 SDK 在 CI 中可能不可行（私有 PyPI、体积过大、需要认证）
- 在多个测试文件中分别定义 stub 会导致类型不一致

## 方案：轻量 Dataclass Stub + sys.modules 注入

### 核心思路

用 `@dataclass` 定义只包含测试所需字段的轻量替代类型，通过 `sys.modules` 注入使业务代码的 `import` 语句拿到 stub 而非报错。

### Stub 类型定义

```python
# tests/_sdk_stubs.py
"""SDK message stubs — 所有 stub 集中定义，单一来源。

SDK 未安装时，这些 stub 类被注入到 sys.modules，
使业务代码的 isinstance 检查正常工作。
SDK 已安装时，使用真实类型，不做任何覆盖。
"""

import sys
from dataclasses import dataclass
from unittest.mock import MagicMock


# ── 消息内容块 ───────────────────────────────────────────────────────

@dataclass
class TextBlock:
    text: str
    type: str = "text"


@dataclass
class ToolUseBlock:
    name: str
    input: dict
    id: str
    type: str = "tool_use"


@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: str
    is_error: bool = False
    type: str = "tool_result"


# ── 消息容器 ─────────────────────────────────────────────────────────

@dataclass
class AssistantMessage:
    content: list


@dataclass
class UserMessage:
    content: list


@dataclass
class ResultMessage:
    session_id: str = "test-session"
    usage: dict | None = None
    total_cost_usd: float = 0.0
    duration_ms: int = 100
    is_error: bool = False
```

### sys.modules 条件注入

```python
# tests/_sdk_stubs.py（续）

# ── 条件注入：只在 SDK 未安装时生效 ─────────────────────────────────

_SDK_INSTALLED = "claude_agent_sdk" in sys.modules or (
    __import__("importlib").util.find_spec("claude_agent_sdk") is not None
)

if not _SDK_INSTALLED:
    # 用 MagicMock 作为模块骨架，挂载真实 dataclass 类型
    _mock_sdk = MagicMock()
    _mock_sdk.TextBlock = TextBlock
    _mock_sdk.ToolUseBlock = ToolUseBlock
    _mock_sdk.ToolResultBlock = ToolResultBlock
    _mock_sdk.AssistantMessage = AssistantMessage
    _mock_sdk.UserMessage = UserMessage
    _mock_sdk.ResultMessage = ResultMessage

    # 注入到 sys.modules，后续 import claude_agent_sdk 会拿到 stub
    sys.modules["claude_agent_sdk"] = _mock_sdk
```

关键设计：`MagicMock()` 作为模块对象，真实 `dataclass` 作为属性挂载。这样：

- `from claude_agent_sdk import TextBlock` 拿到的是真实 dataclass，`isinstance()` 正常工作
- 访问未定义的属性（如 `claude_agent_sdk.some_other_thing`）返回 MagicMock，不会报错

## 使用方式

```python
# tests/conftest.py
# 必须在任何业务模块 import 之前执行
import tests._sdk_stubs  # noqa: F401  # 模块加载时自动注入
```

或更显式的写法：

```python
# tests/conftest.py
from tests._sdk_stubs import ensure_stubs
ensure_stubs()  # 如果 SDK 未安装，注入 stub
```

测试中正常使用 stub 类型构造测试数据：

```python
# tests/test_session.py
from tests._sdk_stubs import TextBlock, ToolUseBlock, AssistantMessage

def test_extracts_text_from_response():
    msg = AssistantMessage(content=[
        TextBlock(text="Hello"),
        ToolUseBlock(name="read_file", input={"path": "x.py"}, id="t1"),
    ])
    texts = extract_texts(msg)
    assert texts == ["Hello"]

def test_handles_tool_use_blocks():
    msg = AssistantMessage(content=[
        ToolUseBlock(name="bash", input={"cmd": "ls"}, id="t2"),
    ])
    tools = extract_tool_calls(msg)
    assert len(tools) == 1
    assert tools[0].name == "bash"
```

## vs 其他方案对比

| 方案 | isinstance | 接口一致 | CI 友好 | 维护成本 |
|------|-----------|---------|--------|---------|
| MagicMock | ✗ | ✗ | ✓ | 低 |
| 安装真实 SDK | ✓ | ✓ | ✗ | 低 |
| Dataclass Stub | ✓ | ✓ | ✓ | 中 |

- **MagicMock**：快速但 `isinstance()` 失效，类型分派逻辑无法测试
- **安装真实 SDK**：最准确，但 CI 环境可能无法安装（私有包、认证、体积）
- **Dataclass Stub**：平衡方案——类型检查通过，CI 无外部依赖，代价是需要手动维护 stub 字段

## 适用场景

- 依赖重量级 SDK 的服务：LLM SDK（OpenAI、Anthropic）、云服务 SDK（AWS、GCP）、科学计算库
- CI 环境无法安装完整 SDK（私有 PyPI、许可证限制、安装耗时过长）
- 业务代码中有 `isinstance()` 类型分派，纯 MagicMock 无法覆盖

## 关键经验

- **Stub 只覆盖测试用到的字段**，不需要完整实现 SDK 的每个类和方法
- **条件注入**：SDK 已安装时不覆盖，确保集成测试环境使用真实类型
- **单一来源**：所有 stub 集中定义在一个文件（如 `tests/_sdk_stubs.py`），避免多处定义导致类型不一致
- **MagicMock 作骨架 + dataclass 作类型**：兼顾灵活性（未定义属性不报错）和正确性（`isinstance` 通过）

> 参见 [audit-checklist.md](../audit-checklist.md) P1 Mock 边界、[build-tips.md](../build-tips.md) §5。
