# 示例：状态机测试 — 不可变值对象与持久化恢复

## 问题

状态机是后端服务中最容易出 bug 的部分——状态转换规则多、边界条件多、并发下更容易出错。常见问题：

1. **非法转换未拒绝**：跳过中间状态直接到终态，或从终态"复活"
2. **可变状态被意外修改**：多个引用共享同一个状态对象，一处修改全局可见
3. **终态竞争**：两个并发请求同时尝试终结任务，一个成功一个覆盖
4. **重启后状态不一致**：进程崩溃时 RUNNING 状态的节点既没完成也没回滚，重启后卡死

## 模式 1：不可变值对象 + First-Writer-Wins

核心思路：用 frozen dataclass 表示状态，状态转换返回新对象而非修改原对象。终态一旦设定，后续 finalize 调用幂等返回 `self`。

```python
@dataclass(frozen=True)
class TaskState:
    """不可变状态对象——所有转换返回新实例。"""
    phase: Phase             # queued / assigned / running
    terminal: Terminal | None = None  # complete / failed / canceled

    @classmethod
    def initial(cls) -> TaskState:
        return cls(phase=Phase.queued)

    @property
    def is_terminal(self) -> bool:
        return self.terminal is not None

    def apply_event(self, event: Event) -> TaskState:
        if self.is_terminal:
            return self                    # 终态阻止一切转换
        new_phase = TRANSITION_TABLE.get((self.phase, event))
        if new_phase is None:
            return self                    # 非法转换 → 幂等返回
        return TaskState(phase=new_phase)

    def finalize(self, terminal: Terminal) -> TaskState:
        if self.is_terminal:
            return self                    # first-writer-wins
        return TaskState(phase=self.phase, terminal=terminal)
```

### 测试要点

#### 1. 初始状态

```python
class TestInitialState:
    def test_initial_is_queued(self):
        state = TaskState.initial()
        assert state.phase == Phase.queued

    def test_initial_has_no_terminal(self):
        state = TaskState.initial()
        assert state.terminal is None
        assert state.is_terminal is False
```

#### 2. 合法转换返回新对象

```python
class TestLegalTransitions:
    def test_queued_to_assigned(self):
        state = TaskState.initial()
        new = state.apply_event(Event.slot_available)
        assert new.phase == Phase.assigned
        assert new is not state            # 新对象

    def test_original_not_mutated(self):
        state = TaskState.initial()
        state.apply_event(Event.slot_available)
        assert state.phase == Phase.queued  # frozen，原对象不变
```

#### 3. 非法转换被拒绝（幂等返回 self）

```python
class TestIllegalTransitions:
    def test_invalid_event_returns_self(self):
        state = TaskState.initial()
        new = state.apply_event(Event.first_business_event)  # queued 不能直接跳到 running
        assert new is state                # 身份检查：完全是同一个对象
```

#### 4. 终态幂等 - First-Writer-Wins

```python
class TestTerminalIdempotent:
    def test_second_finalize_returns_self(self):
        """第一个到达终态的写入胜出，后续 finalize 是 no-op。"""
        state = TaskState(phase=Phase.running)
        first = state.finalize(Terminal.complete)
        second = first.finalize(Terminal.failed)
        assert second is first             # 用 is 检查身份
        assert second.terminal == Terminal.complete

    def test_apply_event_after_terminal_blocked(self):
        """终态阻止所有调度转换。"""
        state = TaskState(phase=Phase.queued, terminal=Terminal.canceled)
        new = state.apply_event(Event.slot_available)
        assert new is state
```

#### 5. 不可变性保证

```python
class TestFrozenDataclass:
    def test_cannot_set_phase(self):
        state = TaskState.initial()
        with pytest.raises(AttributeError):
            state.phase = Phase.running     # frozen=True 禁止赋值
```

#### 6. 完整生命周期

```python
class TestFullLifecycle:
    def test_happy_path(self):
        """queued → assigned → running → complete"""
        s = TaskState.initial()
        assert s.phase == Phase.queued

        s = s.apply_event(Event.slot_available)
        assert s.phase == Phase.assigned

        s = s.apply_event(Event.first_business_event)
        assert s.phase == Phase.running

        s = s.finalize(Terminal.complete)
        assert s.is_terminal is True
        assert s.terminal == Terminal.complete

    def test_cancel_from_queued(self):
        """任意阶段都可以被取消。"""
        s = TaskState.initial()
        s = s.finalize(Terminal.canceled)
        assert s.terminal == Terminal.canceled
        assert s.phase == Phase.queued      # 调度阶段保留
```

## 模式 2：文件持久化 + 重启恢复

核心思路：DAG 图的节点状态持久化到文件。进程重启时，已完成节点保持 `completed`，而中断的 `running` 节点自动重置为 `pending`——因为执行被打断了，需要重跑。

```python
class GraphExecutor:
    def __init__(self, graph_path: Path):
        self._graph = self._load_or_create(graph_path)

    def _load_or_create(self, path: Path) -> Graph | None:
        if not path.exists():
            return None
        graph = Graph.load(path)
        # 关键：RUNNING → PENDING（执行被中断，需要重跑）
        for node in graph.nodes.values():
            if node.state == "running":
                node.state = "pending"
        return graph
```

### 测试要点

#### 1. 无持久化文件时返回空

```python
class TestLoadOrCreate:
    def test_no_file_returns_none(self, task_dir):
        executor = GraphExecutor(task_dir / "graph.json")
        assert executor._graph is None
```

#### 2. 加载已有图

```python
    def test_loads_existing_graph(self, task_dir):
        graph = build_graph(["node_a", "node_b"])
        graph.save(task_dir / "graph.json")

        executor = GraphExecutor(task_dir / "graph.json")
        assert executor._graph is not None
        assert len(executor._graph.nodes) > 0
```

#### 3. RUNNING 节点重启后重置为 PENDING

```python
    def test_running_nodes_reset_to_pending(self, task_dir):
        """重启时 RUNNING → PENDING：执行被中断，必须重跑。"""
        graph = build_graph(["node_a", "node_b"])
        graph.nodes["node_a"].state = "running"
        graph.nodes["node_b"].state = "running"
        graph.save(task_dir / "graph.json")

        executor = GraphExecutor(task_dir / "graph.json")
        assert executor._graph.nodes["node_a"].state == "pending"
        assert executor._graph.nodes["node_b"].state == "pending"
```

#### 4. COMPLETED 节点保持不变

```python
    def test_completed_nodes_preserved(self, task_dir):
        """已完成的节点不需要重跑。"""
        graph = build_graph(["node_a", "node_b"])
        graph.nodes["node_a"].state = "completed"
        graph.nodes["node_a"].output = Output(text="done")
        graph.save(task_dir / "graph.json")

        executor = GraphExecutor(task_dir / "graph.json")
        assert executor._graph.nodes["node_a"].state == "completed"
        assert executor._graph.nodes["node_a"].output.text == "done"
```

## 适用场景

- **任务状态管理**：异步任务的 queued → running → complete/failed 流转
- **工作流引擎**：DAG 节点编排、多步骤流水线
- **订单状态**：待支付 → 已支付 → 已发货 → 已完成 / 已退款
- **审批流程**：待审批 → 审批中 → 已通过 / 已拒绝 / 已撤回

## 状态机测试 Checklist

| 检查项 | 为什么重要 |
|--------|-----------|
| 初始状态正确 | 确保工厂方法/构造函数设置的默认值符合预期 |
| 合法转换返回新对象 | 验证状态确实发生了变化，且不可变语义成立 |
| 非法转换被拒绝 | 防止跳过中间状态或从终态"复活" |
| 终态幂等（first-writer-wins） | 防止并发请求覆盖已有的终态结果 |
| 不可变性保证 | frozen dataclass 不能被直接赋值修改 |
| 完整生命周期 | 端到端验证 happy path 和异常路径 |
| 持久化 + 重启恢复 | RUNNING 重置为 PENDING，COMPLETED 保持不变 |
| 并发安全 | 多线程/多进程下状态转换不丢失不冲突 |

> 参见 [audit-checklist.md](../audit-checklist.md) P0 核心逻辑测试。
