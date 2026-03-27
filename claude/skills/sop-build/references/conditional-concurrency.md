# 条件检查：分布式并发控制

> 当服务涉及分布式锁、任务队列、或多副本并发修改同一资源时，以下检查项适用。
> 这是通用 [audit-checklist.md](audit-checklist.md) 的补充。

---

## 适用场景

- 多副本部署下需要互斥访问共享资源
- 有任务队列和并发执行限制
- 需要防止重复提交或重复处理

## Audit Checklist

### 分布式锁

- [ ] 并发修改同一资源时是否有锁机制？（Redis SET NX EX / 数据库乐观锁）
- [ ] 锁释放是否使用 CAS（check-and-delete）而非直接 DEL？
- [ ] 长时间占用的锁是否有 TTL 自动过期？
- [ ] 是否有 stale lock 清理机制？
- [ ] Lua 脚本（如有）是否集中管理？

### 任务调度

- [ ] 是否有全局和用户级的并发任务数限制？
- [ ] 任务队列是 FIFO 还是优先级？是否公平？
- [ ] 任务超时是否有处理？（不是永远卡在 processing）
- [ ] 服务重启后，进行中的任务是否被正确标记为 failed？

### 数据去重

- [ ] 重复提交是否使用数据库唯一约束而非 SELECT-before-INSERT？
- [ ] 幂等操作是否有 idempotency key？

### Leader Election（如有全局定时任务）

- [ ] 全局任务（watchdog、清理、聚合）是否只在一个副本执行？
- [ ] Leader 是否有 TTL 和续期机制？
- [ ] Leader 失败后是否有其他副本接替？

## Build Tips

### CAS 锁释放

锁释放必须用 CAS，否则会误删其他请求的锁：

```lua
-- 只删除自己持有的锁
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

为什么不能直接 DEL：

```text
请求 A 获取锁 → 锁过期 → 请求 B 获取锁 → 请求 A finally DEL → 删掉了 B 的锁
```

### 并发任务限制

```python
MAX_TASK_NUM_GLOBAL: int = 2    # 总资源限制
MAX_TASK_NUM_PER_USER: int = 1  # 每用户公平限制

# 全局 FIFO + 用户级 guard
async def promote_next():
    for task in await get_pending_ordered_by_created():
        if await can_start_for_user(task.user_id):
            await start_task(task)
            break
```

### 数据库级去重

```python
# 用唯一约束而非代码检查
try:
    await repo.insert(event)  # UNIQUE(task_id, dedup_key)
except IntegrityError:
    pass  # 幂等处理
```

> 完整示例见 [examples/concurrency-hardening.md](examples/concurrency-hardening.md)。
