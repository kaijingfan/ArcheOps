# 条件检查：分布式并发控制测试

> 当服务涉及分布式锁、任务队列、或多副本并发时，以下测试检查项适用。
> 这是通用 [audit-checklist.md](audit-checklist.md) 的补充。

---

## 适用场景

- 多副本部署下需要互斥访问共享资源
- 有任务队列和并发执行限制
- 使用 Redis 做分布式锁或 leader election

## Audit Checklist

### 分布式锁测试

- [ ] CAS 释放是否有测试？（只删除自己持有的锁，不误删他人的）
- [ ] Stale lock 清理是否有测试？（TTL 过期后新持有者可获取）
- [ ] 锁竞争是否有测试？（两个请求同时获取，只有一个成功）
- [ ] 锁续期是否有测试？（长任务需要续期，过期会被其他实例接管）

### Leader Election 测试

- [ ] SET NX + TTL 语义是否有测试？（只有一个实例成为 leader）
- [ ] Leader 续期是否有测试？（TTL 续期成功 vs 续期失败立即 step-down）
- [ ] Leader 失败后切换是否有测试？（另一个实例接替）
- [ ] 多候选人竞争是否有测试？

### 任务调度测试

- [ ] Always-queue-first 语义是否有测试？（提交后立即返回 queued）
- [ ] 全局和用户级并发限制是否有测试？
- [ ] FIFO 顺序是否有测试？
- [ ] 任务取消后资源释放是否有测试？（slot 释放，下一个任务可启动）

### Stream Lease 测试

- [ ] Lease 获取/释放是否有测试？
- [ ] Lease holder 验证是否有测试？（只有持有者能操作）
- [ ] 心跳失败是否有测试？（续期失败 → is_lost = True → step-down）

### 原子性测试

- [ ] Lua 脚本的原子性是否有测试？（并发请求下行为正确）
- [ ] 幂等操作是否有测试？（重复调用结果一致）

### 数据去重测试

- [ ] 唯一约束 + IntegrityError 处理是否有测试？
- [ ] 并发 INSERT 是否有测试？（两个请求同时插入，只有一个成功）

## Build Tips

### fakeredis 测试 CAS 模式

```python
import fakeredis
import pytest

@pytest.fixture
def redis():
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server, decode_responses=True)
    yield client
    client.close()

class TestCASLockRelease:
    LOCK_KEY = "lock:conv:task_turn"

    def test_release_own_lock(self, redis):
        """持有者可以释放自己的锁"""
        redis.set(self.LOCK_KEY, "task_A")
        # CAS: 只在值匹配时删除
        result = redis.eval(
            "if redis.call('GET', KEYS[1]) == ARGV[1] then "
            "return redis.call('DEL', KEYS[1]) else return 0 end",
            1, self.LOCK_KEY, "task_A"
        )
        assert result == 1
        assert redis.get(self.LOCK_KEY) is None

    def test_cannot_release_others_lock(self, redis):
        """不能释放他人持有的锁"""
        redis.set(self.LOCK_KEY, "task_B")
        result = redis.eval(
            "if redis.call('GET', KEYS[1]) == ARGV[1] then "
            "return redis.call('DEL', KEYS[1]) else return 0 end",
            1, self.LOCK_KEY, "task_A"
        )
        assert result == 0
        assert redis.get(self.LOCK_KEY) == "task_B"  # B's lock preserved

    def test_stale_lock_cleanup(self, redis):
        """TTL 过期后新持有者可获取"""
        redis.set(self.LOCK_KEY, "old_holder", ex=1)
        import time; time.sleep(1.1)
        acquired = redis.set(self.LOCK_KEY, "new_holder", nx=True, ex=30)
        assert acquired is True
```

### asyncio.gather 并发竞争测试

```python
import asyncio
import pytest

@pytest.mark.asyncio
async def test_concurrent_send_and_restore():
    """send_message 和 restore_turn 不能同时执行"""
    call_log: list[str] = []
    op_lock = asyncio.Lock()

    async def send_message():
        async with op_lock:
            call_log.append("send_start")
            await asyncio.sleep(0.1)  # simulate work
            call_log.append("send_end")

    async def restore_turn():
        async with op_lock:
            call_log.append("restore_start")
            await asyncio.sleep(0.1)
            call_log.append("restore_end")

    await asyncio.gather(send_message(), restore_turn())
    # Lock ensures serialization: one must complete before the other starts
    assert call_log[0:2] in [
        ["send_start", "send_end"],
        ["restore_start", "restore_end"],
    ]

@pytest.mark.asyncio
async def test_create_task_race():
    """两个并发 create_task 只有一个成功"""
    results = await asyncio.gather(
        create_task("task_1"),
        create_task("task_1"),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
```

### Runtime Config Guard 测试

```python
class TestRuntimeConfigGuards:
    """生产环境阻止不安全的配置"""

    def test_blocks_memory_store_in_production(self):
        with pytest.raises(RuntimeError, match="not allowed in production"):
            validate_multi_instance_config(
                use_memory_store=True,
                redis_type="real",
                database_type="mysql",
            )

    def test_blocks_sqlite_in_production(self):
        with pytest.raises(RuntimeError, match="not allowed in production"):
            validate_multi_instance_config(
                use_memory_store=False,
                redis_type="real",
                database_type="sqlite",
            )

    def test_allows_safe_production_config(self):
        # Should not raise
        validate_multi_instance_config(
            use_memory_store=False,
            redis_type="real",
            database_type="mysql",
        )
```

> 完整示例见 [examples/concurrency-testing.md](examples/concurrency-testing.md)。
