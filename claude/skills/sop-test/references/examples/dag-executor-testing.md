# 示例：DAG 执行器测试 — 状态恢复、依赖检查与优雅停机

## 问题

DAG/工作流执行器是复杂的有状态系统：节点有前置依赖、状态需要持久化、重启后需要恢复、取消需要传播。与普通业务逻辑不同，DAG 测试的核心是**状态转换和依赖关系**，而不是具体的计算逻辑。

典型的挑战：

1. **崩溃恢复**：进程重启后，RUNNING 的节点处于不确定状态，需要重置重跑
2. **命令幂等**：同一条 init 命令被重复消费不应产生副作用
3. **前置条件组合**：节点就绪取决于 predecessor 状态 + 文件存在性 + 条件分支，组合爆炸
4. **优雅停机**：drain mode 下完成当前工作、不启动新任务、最终退出

## 模式 1: Graph 加载与状态恢复

从文件加载已有 DAG 图时，需要处理中断场景——RUNNING 节点不可信（可能是进程被 kill 时正在执行的），必须重置为 PENDING 重跑；已 COMPLETED 的节点保持不变。

```python
class TestLoadOrCreate:
    """Executor 初始化: 加载已有图或返回 None。"""

    def test_no_graph_file_returns_none(self, task_dir, narrator_dir, mock_narrator):
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        assert executor._graph is None

    def test_running_nodes_reset_to_pending(self, task_dir, narrator_dir, mock_narrator):
        """加载时 RUNNING → PENDING。"""
        graph = build_initial_graph(["e0"], str(task_dir), str(narrator_dir))
        graph.nodes["C1"].state = "running"
        graph.nodes["C2"].state = "running"
        graph.save(narrator_dir / "graph" / "cot_graph.json")

        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        assert executor._graph.nodes["C1"].state == "pending"
        assert executor._graph.nodes["C2"].state == "pending"

    def test_completed_nodes_preserved(self, task_dir, narrator_dir, mock_narrator):
        """加载时 COMPLETED 节点不变。"""
        graph = build_initial_graph(["e0"], str(task_dir), str(narrator_dir))
        graph.nodes["C1"].state = "completed"
        graph.nodes["C1"].output = CotNodeOutput(text="done", completed_at="t0")
        graph.save(narrator_dir / "graph" / "cot_graph.json")

        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        assert executor._graph.nodes["C1"].state == "completed"
        assert executor._graph.nodes["C1"].output.text == "done"
```

关键点：测试三种初始状态（无文件、有 RUNNING 节点、有 COMPLETED 节点），确保恢复逻辑正确覆盖所有分支。

## 模式 2: 命令消费与 Offset 追踪

执行器通过 JSONL 命令队列接收指令（`init_graph`、`extend_round`）。测试要覆盖：初始化、动态扩展、幂等性、offset 持久化。

```python
class TestConsumeCommands:
    def test_init_graph_command(self, task_dir, narrator_dir, mock_narrator):
        """init_graph 命令 → 构建图。"""
        queue_path = narrator_dir / "graph" / "cot_command_queue.jsonl"
        queue_path.write_text(
            json.dumps({"cmd": "init_graph", "entity_ids": ["e0"], "round_id": 1}) + "\n"
        )
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        executor._consume_commands()
        assert executor._graph is not None
        assert len(executor._graph.nodes) == 14

    def test_init_graph_idempotent(self, task_dir, narrator_dir, mock_narrator):
        """重复 init_graph → 只构建一次。"""
        queue_path = narrator_dir / "graph" / "cot_command_queue.jsonl"
        queue_path.write_text(
            json.dumps({"cmd": "init_graph", "entity_ids": ["e0"], "round_id": 1}) + "\n"
            + json.dumps({"cmd": "init_graph", "entity_ids": ["e0"], "round_id": 1}) + "\n"
        )
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        executor._consume_commands()
        assert len(executor._graph.nodes) == 14  # 不是 28

    def test_offset_tracking(self, task_dir, narrator_dir, mock_narrator):
        """消费后 offset 更新, 新命令追加后只消费新行。"""
        queue_path = narrator_dir / "graph" / "cot_command_queue.jsonl"
        queue_path.write_text(
            json.dumps({"cmd": "init_graph", "entity_ids": ["e0"], "round_id": 1}) + "\n"
        )
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        executor._consume_commands()
        assert executor._cmd_offset == 1

        # 追加 extend_round
        with open(queue_path, "a") as f:
            f.write(json.dumps({"cmd": "extend_round", "round_id": 2}) + "\n")

        executor._consume_commands()
        assert executor._cmd_offset == 2
        assert "C7_R2" in executor._graph.nodes
```

关键点：offset 追踪保证重启后从断点继续消费，不会重复处理已消费的命令。`extend_round` 动态扩展图结构是 DAG 系统的常见需求（多轮迭代场景）。

## 模式 3: 前置条件检查

节点就绪条件是组合判定：predecessor 全部完成 **且** 文件依赖存在。文件依赖支持 glob 模式匹配，适应不同工具链的输出格式。

```python
class TestCheckReady:
    def test_c1_ready_when_files_exist(self, task_dir, narrator_dir, mock_narrator):
        """C1: 无 predecessor, 文件存在 → ready。"""
        executor = self._setup_executor_with_graph(task_dir, narrator_dir, mock_narrator)
        (task_dir / "entities" / "e0").mkdir(parents=True)
        (task_dir / "entities" / "e0" / "meta.json").write_text("{}")
        (task_dir / "task_meta.json").write_text("{}")
        assert executor._check_ready(executor._graph.nodes["C1"]) is True

    def test_c2_not_ready_predecessor_pending(self, task_dir, narrator_dir, mock_narrator):
        """C2: predecessor C1 未完成 → not ready。"""
        executor = self._setup_executor_with_graph(task_dir, narrator_dir, mock_narrator)
        (task_dir / "entities" / "e0").mkdir(parents=True)
        (task_dir / "entities" / "e0" / "annotation_raw.json").write_text("{}")
        assert executor._check_ready(executor._graph.nodes["C2"]) is False

    def test_glob_first_file_match(self, task_dir, narrator_dir, mock_narrator):
        """C8: glob_first 匹配 jobs/*/model_*.cif。"""
        executor = self._setup_executor_with_graph(task_dir, narrator_dir, mock_narrator)
        executor._graph.nodes["C7_R1"].state = "completed"

        # 不创建文件 → not ready
        assert executor._check_ready(executor._graph.nodes["C8_R1"]) is False

        # 创建匹配文件 → ready
        job_dir = task_dir / "rounds" / "round_1" / "jobs" / "job_001"
        job_dir.mkdir(parents=True)
        (job_dir / "model_0.cif").write_text("ATOM")
        assert executor._check_ready(executor._graph.nodes["C8_R1"]) is True

    def test_glob_first_matches_pdb(self, task_dir, narrator_dir, mock_narrator):
        """glob_first 也匹配 .pdb 文件 (不同工具链的输出格式)。"""
        executor = self._setup_executor_with_graph(task_dir, narrator_dir, mock_narrator)
        executor._graph.nodes["C7_R1"].state = "completed"
        job_dir = task_dir / "rounds" / "round_1" / "jobs" / "job_001"
        job_dir.mkdir(parents=True)
        (job_dir / "model_0.pdb").write_text("ATOM")
        assert executor._check_ready(executor._graph.nodes["C8_R1"]) is True
```

关键点：文件系统是 DAG 的外部状态。用 `tmp_path` fixture 做完全隔离，每个测试创建所需的最小文件集合。glob 模式匹配（`*.cif`、`*.pdb`）需要覆盖实际出现的各种输出格式。

## 模式 4: 条件分支

DAG 中的条件节点根据外部决策文件（`decision.json`）决定后续路径。不同决策激活不同的分支节点。

```python
class TestEvalCondition:
    def test_resample_condition_true(self, task_dir, narrator_dir, mock_narrator):
        executor = self._setup(task_dir, narrator_dir, mock_narrator)
        decision_dir = task_dir / "rounds" / "round_1"
        decision_dir.mkdir(parents=True)
        (decision_dir / "decision.json").write_text(
            json.dumps({"decision": "resample"})
        )
        assert executor._eval_condition(executor._graph.nodes["C13_R1"]) is True

    def test_resample_condition_false_when_accept(self, task_dir, narrator_dir, mock_narrator):
        executor = self._setup(task_dir, narrator_dir, mock_narrator)
        decision_dir = task_dir / "rounds" / "round_1"
        decision_dir.mkdir(parents=True)
        (decision_dir / "decision.json").write_text(
            json.dumps({"decision": "accept"})
        )
        assert executor._eval_condition(executor._graph.nodes["C13_R1"]) is False

    def test_final_condition_true_on_accept(self, task_dir, narrator_dir, mock_narrator):
        executor = self._setup(task_dir, narrator_dir, mock_narrator)
        decision_dir = task_dir / "rounds" / "round_1"
        decision_dir.mkdir(parents=True)
        (decision_dir / "decision.json").write_text(
            json.dumps({"decision": "accept"})
        )
        assert executor._eval_condition(executor._graph.nodes["C15_R1"]) is True

    def test_condition_false_when_no_decision_file(self, task_dir, narrator_dir, mock_narrator):
        executor = self._setup(task_dir, narrator_dir, mock_narrator)
        assert executor._eval_condition(executor._graph.nodes["C13_R1"]) is False
```

关键点：条件分支测试覆盖三种路径（`resample`→继续迭代、`accept`→结束、`report_best`→结束）以及决策文件缺失的防御情况。每种决策对应不同的节点激活/跳过组合。

## 模式 5: Drain Mode（优雅停机）

`drain_mode=True` 时，执行器完成当前可执行的节点后退出，不再启动新节点。这是生产环境中部署/滚动更新的关键机制。

```python
class TestDrainModeBreaksOnNoProgress:
    """drain_mode=True 下, pending 节点无法就绪 → 一轮后退出。"""

    @pytest.mark.asyncio
    async def test_pending_nodes_with_unmet_deps(self, task_dir, narrator_dir, mock_narrator):
        """图有 pending 节点但文件依赖不满足 → run() 在一次迭代后退出。"""
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        executor._graph = _build_graph_with_pending_nodes(task_dir, narrator_dir)
        executor._persist()

        events = []
        async for event in executor.run(drain_mode=True):
            events.append(event)

        # 不应产出事件 (没有节点能执行)
        assert events == []

    @pytest.mark.asyncio
    async def test_no_graph_breaks_immediately(self, task_dir, narrator_dir, mock_narrator):
        """图未创建 + 无命令 → drain_mode 立即退出。"""
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        assert executor._graph is None

        events = []
        async for event in executor.run(drain_mode=True):
            events.append(event)
        assert events == []


class TestDrainModeCompletesReadyNodes:
    """drain_mode=True 下, 有可执行节点 → 先执行再退出。"""

    @pytest.mark.asyncio
    async def test_ready_node_executed_then_exits(self, task_dir, narrator_dir, mock_narrator):
        """C1 文件依赖满足 → 执行后退出。"""
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        graph = build_initial_graph(["e0"], str(task_dir), str(narrator_dir))
        executor._graph = graph
        executor._persist()

        # 创建 C1 的文件依赖
        c1 = graph.nodes["C1"]
        for f in c1.files:
            fp = task_dir / f
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text("{}")

        events = []
        async for event in executor.run(drain_mode=True):
            events.append(event)

        assert len(events) >= 1
        assert events[0].step == "C1"
        assert graph.nodes["C1"].state == "completed"


class TestNormalModeKeepsPolling:
    """对比: 非 drain_mode → 不短路, 需 cancel 才能退出。"""

    @pytest.mark.asyncio
    async def test_normal_mode_does_not_break_on_no_progress(
        self, task_dir, narrator_dir, mock_narrator
    ):
        executor = make_executor(task_dir, narrator_dir, mock_narrator)
        executor._graph = _build_graph_with_pending_nodes(task_dir, narrator_dir)
        executor._persist()
        executor.POLL_INTERVAL = 0.05

        poll_count = 0
        original_sleep = asyncio.sleep

        async def counting_sleep(seconds):
            nonlocal poll_count
            poll_count += 1
            if poll_count >= 3:
                raise asyncio.CancelledError()
            await original_sleep(seconds)

        with patch("nanocc.narrator.executor.asyncio.sleep", side_effect=counting_sleep):
            with pytest.raises(asyncio.CancelledError):
                async for _ in executor.run(drain_mode=False):
                    pass

        # 至少 poll 3 次才退出 (不像 drain_mode 一次就退出)
        assert poll_count >= 3
```

关键点：drain mode 测试需要同时验证两面——"drain mode 下确实退出"和"非 drain mode 下不退出"。后者用 `counting_sleep` + `CancelledError` 模拟超时取消。

## 模式 6: AsyncMock Side Effects

用 `AsyncMock` 的 `side_effect` 模拟异步操作的各种结果——成功、失败、超时。配合 `async for` 收集事件序列，验证执行顺序和错误处理。

```python
class TestRunMainLoop:
    @pytest.mark.asyncio
    async def test_fail_fast(self, task_dir, narrator_dir, mock_narrator):
        """节点执行失败 → run() 立即终止。"""
        (task_dir / "entities" / "e0").mkdir(parents=True)
        (task_dir / "entities" / "e0" / "meta.json").write_text("{}")
        (task_dir / "task_meta.json").write_text("{}")

        queue = narrator_dir / "graph" / "cot_command_queue.jsonl"
        queue.write_text(
            json.dumps({"cmd": "init_graph", "entity_ids": ["e0"], "round_id": 1}) + "\n"
        )

        # 用 side_effect 让 narrator 抛异常
        mock_narrator.rewrite = AsyncMock(side_effect=RuntimeError("LLM API error"))

        executor = CotGraphExecutor(task_dir, narrator_dir, mock_narrator)

        events = []
        async for event in executor.run():
            events.append(event)

        # C1 失败, run() 立即返回
        assert executor._graph.nodes["C1"].state == "failed"
        assert len(events) == 0  # 失败节点不 yield 事件
```

关键点：`side_effect` 可以是异常（模拟失败）、可调用对象（模拟动态行为）或值列表（模拟多次调用返回不同结果）。对于 async generator 模式的执行器，用 `async for` 收集所有 yield 出的事件是最自然的断言方式。

## 测试基础设施

### Fixture 设计

```python
@pytest.fixture
def task_dir(tmp_path):
    """用 tmp_path 隔离文件系统状态。"""
    d = tmp_path / "tasks" / "task_001"
    d.mkdir(parents=True)
    return d

@pytest.fixture
def narrator_dir(tmp_path):
    """创建 narrator 目录结构。"""
    d = tmp_path / "narrator" / "task_001"
    d.mkdir(parents=True)
    (d / "graph").mkdir()
    (d / "cot").mkdir()
    return d

@pytest.fixture
def mock_narrator():
    """Mock 执行组件，只测试调度组件。"""
    narrator = MagicMock()
    narrator.rewrite = AsyncMock(return_value="mocked CoT text")
    return narrator
```

核心原则：**Mock narrator（执行节点的组件），测试 executor（调度组件）**。文件系统是 DAG 的外部状态，用 `tmp_path` 做完全隔离，每个测试从零构建所需的最小目录结构。

## 适用场景

- 工作流引擎（Airflow、Prefect 自定义 executor）
- CI/CD pipeline 调度器
- 数据 pipeline（ETL 编排）
- 科学计算流程（多步模拟、迭代优化）
- 任何有节点依赖关系的状态机系统

## 要点

- DAG 测试的核心是**状态转换和依赖关系**，不是业务逻辑——mock 掉实际执行，只测调度
- **文件系统是 DAG 的外部状态**——用 `tmp_path` 做隔离，每个测试只创建最小必要文件
- **恢复语义要显式测试**：RUNNING→PENDING（重跑）、COMPLETED→保持（不重跑）
- **幂等性是命令系统的基本要求**——重复消费同一命令不能产生副作用
- **Drain mode 要同时测试两面**：drain 模式下退出 + 非 drain 模式下不退出
- **条件分支要覆盖所有路径**加上边界情况（文件缺失、决策缺失）

> 参见 [audit-checklist.md](../audit-checklist.md) P0 核心逻辑测试。
