# 示例：并发测试 — 分布式锁、Leader Election 与异步竞态

## 问题

并发代码的正确性难以通过人工 review 保证。锁释放的 CAS 语义、leader election 的 TTL 续期、async 操作的串行化约束——这些逻辑的 bug 往往只在生产环境多副本运行时才暴露。必须有专门的测试覆盖，在 CI 中持续验证这些并发不变量。

## 测试模式

### 模式 1: CAS 锁测试

用 `fakeredis` 模拟 Redis，验证 Compare-And-Swap 锁释放的三个核心语义：持有者可释放自己的锁、不能释放他人的锁、竞态条件下锁不会被误删。

```python
class TestReleaseStaleConvTurnLock:
    """CAS 释放：只删除自己持有的锁，避免误删新持有者的锁。"""

    CONV = "conv_test"

    def test_releases_matching_stale_holder(self, tss: TaskStateService):
        """锁的持有者可以释放自己的锁。"""
        tss.acquire_conv_turn_lock(self.CONV, "stale_task")
        assert tss.release_stale_conv_turn_lock(self.CONV, "stale_task") is True
        assert tss.get_conv_turn_lock_holder(self.CONV) is None

    def test_does_not_release_different_holder(self, tss: TaskStateService):
        """CAS 拒绝释放他人持有的锁。"""
        tss.acquire_conv_turn_lock(self.CONV, "new_task")
        assert tss.release_stale_conv_turn_lock(self.CONV, "stale_task") is False
        assert tss.get_conv_turn_lock_holder(self.CONV) == "new_task"

    def test_race_condition_holder_changes_between_read_and_release(self, tss):
        """模拟竞态：read 和 CAS release 之间锁的持有者发生变更。"""
        tss.acquire_conv_turn_lock(self.CONV, "old_task")
        holder = tss.get_conv_turn_lock_holder(self.CONV)

        # 在读取 holder 之后、CAS 释放之前，锁已经易主
        tss.release_conv_turn_lock(self.CONV, "old_task")
        tss.acquire_conv_turn_lock(self.CONV, "concurrent_task")

        # CAS 释放不应删除新持有者的锁
        assert tss.release_stale_conv_turn_lock(self.CONV, holder) is False
        assert tss.get_conv_turn_lock_holder(self.CONV) == "concurrent_task"
```

**测试要点**：

- 用 `fakeredis` 替代真实 Redis，测试可在无外部依赖下运行
- 覆盖"持有者释放"、"非持有者释放"、"锁不存在"三个分支
- 专门测试 read-then-CAS 之间的竞态窗口：锁在读取后被其他请求获取

### 模式 2: Leader Election 测试

验证 `SET NX + TTL` 的 leader election 语义：单实例可当选、第二实例被拒、TTL 过期后新实例可接管、续期只对自己的锁生效。

```python
class TestWatchdogLeader:
    """Redis-based leader election for watchdog。"""

    @pytest.fixture
    def shared_redis(self):
        server = fakeredis.FakeServer()
        return fakeredis.FakeRedis(server=server, decode_responses=True)

    def test_single_instance_becomes_leader(self, shared_redis):
        acquired = shared_redis.set(LEADER_KEY, "pod-1", nx=True, ex=5)
        assert acquired is True

    def test_second_instance_cannot_acquire(self, shared_redis):
        shared_redis.set(LEADER_KEY, "pod-1", nx=True, ex=5)
        acquired = shared_redis.set(LEADER_KEY, "pod-2", nx=True, ex=5)
        assert acquired is None  # SET NX 失败返回 None

    def test_lock_expires_and_new_leader_takes_over(self, shared_redis):
        shared_redis.set(LEADER_KEY, "pod-1", nx=True, ex=1)
        shared_redis.delete(LEADER_KEY)  # 模拟 TTL 过期
        acquired = shared_redis.set(LEADER_KEY, "pod-2", nx=True, ex=5)
        assert acquired is True

    def test_renew_extends_ttl(self, shared_redis, make_leader):
        leader = make_leader("pod-1", ttl=10)
        shared_redis.set(LEADER_KEY, "pod-1", nx=True, ex=2)
        assert leader._renew_lock() is True
        assert shared_redis.ttl(LEADER_KEY) > 2  # TTL 已续期

    def test_renew_does_not_extend_other_leader(self, shared_redis, make_leader):
        leader_1 = make_leader("pod-1", ttl=10)
        shared_redis.set(LEADER_KEY, "pod-2", nx=True, ex=3)
        assert leader_1._renew_lock() is False  # 不能续期他人的锁
```

**续期失败 → 立即 step-down** 是关键的回归测试：

```python
@pytest.mark.asyncio
async def test_renew_failure_causes_immediate_step_down(self, shared_redis):
    """续期失败必须立刻让位，避免出现 dual-leader。"""
    leader = WatchdogLeader("pod-1", redis_client=shared_redis, lock_ttl_sec=10)
    sweep_count = 0
    stepped_down = False
    stop_event = asyncio.Event()

    async def sweep():
        nonlocal sweep_count, stepped_down
        sweep_count += 1
        if sweep_count == 1:
            shared_redis.delete(LEADER_KEY)  # 模拟 TTL 过期
        if sweep_count == 2:
            stepped_down = True  # step-down 后重新当选并执行了 sweep
            stop_event.set()

    task = asyncio.create_task(leader.run(sweep, interval=0))
    await asyncio.wait_for(stop_event.wait(), timeout=5.0)
    task.cancel()

    assert sweep_count >= 2
    assert stepped_down is True
```

### 模式 3: Async Race 测试

用 `asyncio.gather` + `asyncio.Lock` 验证并发操作的串行化和互斥语义。

```python
@pytest.mark.asyncio
async def test_concurrent_send_and_restore():
    """并发 send_message 和 restore_turn 必须被 lock 串行化。"""
    call_log: list[str] = []
    op_lock = asyncio.Lock()

    async def send_message() -> None:
        async with op_lock:
            call_log.append("send_start")
            await asyncio.sleep(0.02)
            call_log.append("send_end")

    async def restore_turn() -> None:
        async with op_lock:
            call_log.append("restore_start")
            await asyncio.sleep(0.02)
            call_log.append("restore_end")

    await asyncio.gather(send_message(), restore_turn())

    # 操作必须完全串行：一组 start/end 完成后才开始下一组
    assert len(call_log) == 4
    assert call_log[0].endswith("_start")
    assert call_log[1].endswith("_end")
    assert call_log[0].split("_")[0] == call_log[1].split("_")[0]
```

**两个并发 create_task 只有一个成功**：

```python
@pytest.mark.asyncio
async def test_create_task_race():
    """同一 session 的并发 create_task 只允许一个成功。"""
    sm = StreamManager()
    results: list[str | Exception] = [None, None]

    async def try_create(index: int) -> None:
        try:
            task_id = await sm.create_task("race-session", source())
            results[index] = task_id
        except RuntimeError as exc:
            results[index] = exc

    await asyncio.gather(try_create(0), try_create(1))

    successes = [r for r in results if isinstance(r, str)]
    failures = [r for r in results if isinstance(r, RuntimeError)]
    assert len(successes) == 1  # 恰好一个成功
    assert len(failures) == 1   # 恰好一个失败
```

**测试要点**：

- `asyncio.gather` 并发发起两个操作，验证 lock 保证的互斥性
- 用 `call_log` 记录操作顺序，断言 start/end 成对出现且不交叉
- create_task 竞态测试验证"恰好一个成功"的不变量

### 模式 4: Stream Lease 测试

验证 per-task 执行租约的获取/释放、CAS 续期、心跳失败检测。

```python
class TestStreamLease:
    """Redis-backed per-task stream execution lease。"""

    def test_acquire_succeeds_when_free(self, make_lease):
        assert make_lease("task_1").acquire() is True

    def test_acquire_fails_when_held(self, make_lease):
        lease1 = make_lease("task_1", "pod-1")
        lease2 = make_lease("task_1", "pod-2")
        assert lease1.acquire() is True
        assert lease2.acquire() is False  # 已被 pod-1 持有

    def test_release_fails_for_non_holder(self, make_lease):
        lease1 = make_lease("task_1", "pod-1")
        lease2 = make_lease("task_1", "pod-2")
        lease1.acquire()
        assert lease2.release() is False  # CAS 拒绝非持有者释放

    def test_release_is_idempotent(self, make_lease):
        lease = make_lease("task_1")
        lease.acquire()
        assert lease.release() is True
        assert lease.release() is False  # 重复释放安全

    @pytest.mark.asyncio
    async def test_heartbeat_sets_is_lost_on_renew_failure(self, make_lease, lease_redis):
        """心跳续期失败后 is_lost 必须置 True。"""
        lease = make_lease("task_1", "pod-1")
        lease.acquire()

        # 模拟另一个实例抢占了 lease
        lease_redis.set("chatfold:task:stream:lease:task_1", "pod-2")

        await lease.start_heartbeat()
        await asyncio.sleep(0.1)  # 等待心跳检测到续期失败
        lease.stop_heartbeat()

        assert lease.is_lost is True
```

**测试要点**：

- Lease 是 per-task 粒度的分布式锁，不同 task 的 lease 互不影响
- `release` 幂等但区分持有者，防止跨 Pod 误释放
- 心跳失败（续期 CAS 不匹配或 Redis 连接异常）必须触发 `is_lost`，让业务逻辑主动放弃执行

### 模式 5: Runtime Config Guard

阻止生产环境使用不安全配置，在应用启动阶段就 fail-fast。

```python
class TestValidateMultiInstanceConfig:
    """生产环境启动校验：阻止 memory store / in-memory Redis / SQLite。"""

    def _make_settings(self, **overrides) -> Settings:
        defaults = {
            "environment": "production",
            "use_memory_store": False,
            "redis_type": "redis",
            "database_type": "mysql",
        }
        defaults.update(overrides)
        return Settings(**defaults)

    def test_memory_store_blocks_production(self):
        s = self._make_settings(use_memory_store=True)
        with pytest.raises(ValueError, match="use_memory_store=true"):
            s.validate_multi_instance_config()

    def test_sqlite_blocks_production(self):
        s = self._make_settings(database_type="sqlite")
        with pytest.raises(ValueError, match="database_type=sqlite"):
            s.validate_multi_instance_config()

    def test_local_dev_skips_all_checks(self):
        """本地开发环境跳过所有校验。"""
        s = self._make_settings(
            environment="local-dev",
            use_memory_store=True,
            redis_type="in_memory",
            database_type="sqlite",
        )
        s.validate_multi_instance_config()  # 不应抛异常

    def test_multiple_errors_reported_together(self):
        """多个违规项一次性报告，避免逐个修复。"""
        s = self._make_settings(
            use_memory_store=True,
            redis_type="in_memory",
            database_type="sqlite",
        )
        with pytest.raises(ValueError) as exc_info:
            s.validate_multi_instance_config()
        msg = str(exc_info.value)
        assert "use_memory_store" in msg
        assert "redis_type" in msg
        assert "database_type" in msg
```

**测试要点**：

- 不安全配置（memory store、in-memory Redis、SQLite）在非 local-dev 环境必须 `raise`
- 多个违规项聚合报告，开发者一次修完，不用反复 CI 失败
- 参数边界也要覆盖：`heartbeat >= ttl`、`heartbeat = 0`、`max_heartbeat_errors = 0`

## 适用场景

- 多副本部署的服务（K8s Deployment replicas > 1）
- 使用分布式锁（Redis SET NX）做资源互斥
- Leader election / 单例 watchdog
- 任务队列 + 并发控制
- 实时流式服务（SSE/WebSocket）的 per-task lease
- 任何涉及 `asyncio.Lock` 串行化的异步操作

## 交叉引用

> 参见 [conditional-concurrency.md](../conditional-concurrency.md)。
