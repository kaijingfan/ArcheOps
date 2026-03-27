# 示例：并发安全 — 分布式锁与 CAS 操作

## 问题

多副本服务中，用户发起长时间任务时出现并发冲突：

1. **Conv turn lock 误删**：请求 A 获取锁 → 锁过期 → 请求 B 获取锁 → 请求 A 的 finally 块直接 `DEL` → 删掉了 B 的锁
2. **任务重复提交**：两个请求同时通过"无运行任务"检查，都创建了新任务
3. **Watchdog 多副本重复执行**：每个 Pod 都跑 watchdog 清理循环，造成 thundering herd

## 修复方案

### 1. CAS（Check-And-Delete）锁释放

```python
# db/redis_scripts.py — 集中管理 Lua 脚本
LUA_CAS_DEL = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
"""

LUA_CAS_EXPIRE = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("EXPIRE", KEYS[1], ARGV[2])
end
return 0
"""
```

使用：

```python
class TaskStateService:
    def acquire_conv_turn_lock(self, conv_id: str, task_id: str, ttl: int = 30) -> bool:
        """获取对话 turn 锁（同一对话同时只能有一个 turn 在跑）"""
        key = f"{self.prefix}:conv:{conv_id}:turn_lock"
        return self.redis.set(key, task_id, nx=True, ex=ttl)

    def release_conv_turn_lock(self, conv_id: str, task_id: str) -> bool:
        """CAS 释放：只删除自己持有的锁"""
        key = f"{self.prefix}:conv:{conv_id}:turn_lock"
        return self.redis.eval(LUA_CAS_DEL, 1, key, task_id)

    def release_stale_conv_turn_lock(self, conv_id: str, expected_task_id: str) -> bool:
        """清理过期锁（watchdog 用）：只有锁的值匹配才删除"""
        return self.release_conv_turn_lock(conv_id, expected_task_id)
```

### 2. 启动时环境校验

```python
# settings.py
def validate_multi_instance_config(self):
    """生产环境禁止使用不安全的存储配置"""
    if not self.is_local_dev_environment():
        if self.USE_MEMORY_STORE:
            raise RuntimeError(
                "USE_MEMORY_STORE=true is not allowed in production. "
                "Multi-instance requires Redis + MySQL."
            )
        if "localhost" in self.REDIS_HOST or "127.0.0.1" in self.REDIS_HOST:
            raise RuntimeError(
                "Redis on localhost is not allowed in production."
            )
        if "sqlite" in self.DATABASE_URL:
            raise RuntimeError(
                "SQLite is not allowed in production."
            )
```

### 3. Leader Election for Watchdog

```python
# services/watchdog_leader.py
class WatchdogLeader:
    """确保 watchdog 只在一个实例上运行"""

    LEADER_KEY = "myapp:watchdog:leader"

    async def try_become_leader(self, ttl: int = 30) -> bool:
        """尝试成为 leader（SET NX EX）"""
        return self.redis.set(
            self.LEADER_KEY,
            self.instance_id,
            nx=True,
            ex=ttl,
        )

    async def renew_leadership(self, ttl: int = 30) -> bool:
        """续期（CAS EXPIRE，只续自己的）"""
        return self.redis.eval(
            LUA_CAS_EXPIRE, 1,
            self.LEADER_KEY, self.instance_id, ttl,
        )

    async def run(self):
        while True:
            if await self.try_become_leader():
                await self._task_watchdog_sweep()
                await self.renew_leadership()
            await asyncio.sleep(self.interval)
```

### 4. 全局和用户级任务限制

```python
# services/task_scheduler.py
class TaskScheduler:
    async def can_start_task(self, user_id: str) -> tuple[bool, str]:
        global_count = await self.repo.count_active_tasks()
        if global_count >= settings.MAX_TASK_NUM_GLOBAL:
            return False, "System is at capacity"

        user_count = await self.repo.count_active_tasks_for_user(user_id)
        if user_count >= settings.MAX_TASK_NUM_PER_USER:
            return False, "You have reached the concurrent task limit"

        return True, ""

    async def promote_next(self):
        """全局 FIFO 队列 + 用户级 guard"""
        pending = await self.repo.get_pending_tasks_ordered_by_created()
        for task in pending:
            can_start, _ = await self.can_start_task(task.user_id)
            if can_start:
                await self.start_task(task)
                break
```

### 5. 事件去重用唯一约束

```python
# Alembic migration
op.add_column("task_events", sa.Column("dedup_key", sa.String(255)))
op.create_unique_constraint("uq_task_events_dedup", "task_events", ["task_id", "dedup_key"])

# event_processor.py
async def persist_event(self, event: TaskEvent):
    try:
        await self.repo.insert(event)
    except IntegrityError:
        logger.debug(f"Duplicate event skipped: {event.dedup_key}")
```

## 效果

- Conv turn lock 不再被并发请求误删
- Watchdog 在多副本下只有一个实例执行
- GPU 资源不会因为 burst 请求被耗尽
- 事件存储从 4x 重复降到零重复

## Lua 脚本管理原则

- 所有 Lua 脚本集中在 `db/redis_scripts.py`
- 每个脚本有明确的输入输出注释
- 不在业务代码中内联写 Lua
- 测试中用 `lupa` + `fakeredis` 验证 Lua 行为
