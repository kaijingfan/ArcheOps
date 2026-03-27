# 示例：SSE 流式通信韧性

## 问题

某全栈实时服务使用 SSE 推送长时间计算任务的实时进度，踩过以下坑：

1. **Proxy 超时断连**：后端长时间计算（几分钟无输出），Nginx ingress 60s 超时后断开 SSE
2. **双流竞争**：React Strict Mode 或快速操作导致同一任务建立两个 EventSource，事件重复
3. **事件丢失**：SSE 断连后 CONCLUSION 事件丢失，前端永远显示"计算中"
4. **页面刷新丢状态**：刷新后 SSE 没有历史事件回放，已完成的结果消失

## 修复方案

### 1. SSE 心跳保活

```python
# backend/api/v1/endpoints/tasks.py
async def _with_heartbeat(event_gen: AsyncGenerator, interval: float = 15.0):
    """在事件间隔中插入心跳，防止 proxy 超时"""
    import asyncio

    async def heartbeat_wrapper():
        async for event in event_gen:
            yield event

    gen = heartbeat_wrapper()
    while True:
        try:
            event = await asyncio.wait_for(gen.__anext__(), timeout=interval)
            yield event
        except asyncio.TimeoutError:
            # 计算空闲期间发送 SSE 注释作为心跳
            yield f": heartbeat {datetime.now().isoformat()}\n\n"
        except StopAsyncIteration:
            break
```

### 2. 客户端防双流连接

```typescript
// lib/sseManager.ts
const _sseConnecting = new Set<string>();  // 同步锁：正在建立连接的 taskId
const _sseConnections = new Map<string, EventSource>();

async function startStream(taskId: string): Promise<void> {
    // 双重检查：已连接 或 正在连接 都跳过
    if (_sseConnections.has(taskId) || _sseConnecting.has(taskId)) {
        return;
    }

    _sseConnecting.add(taskId);
    try {
        // 获取 SSE ticket（异步，可能耗时）
        const ticket = await fetchSSETicket(taskId);
        const es = new EventSource(`/api/v1/tasks/${taskId}/stream?ticket=${ticket}`);

        _sseConnections.set(taskId, es);

        es.addEventListener("error", () => {
            _sseConnections.delete(taskId);
        });
    } finally {
        // 无论成功失败都释放连接锁
        _sseConnecting.delete(taskId);
    }
}
```

关键：`_sseConnecting` 是同步 Set（不是 async），覆盖 ticket 获取的异步窗口。

### 3. 断连后的状态恢复

**后端**：SSE 断连时无论原因都释放资源

```python
# streaming/task_stream_session.py
async def stream_task(task_id: str):
    try:
        async for event in compute_events:
            yield format_sse(event)
            await persist_event(event)
    except (ConnectionError, GeneratorExit):
        logger.warning(f"SSE disconnected for task {task_id}")
    finally:
        # 无论正常关闭还是异常断开，都释放锁和更新状态
        await release_conv_turn_lock(task.conv_id, task_id)
        await finalize_task(task_id)
```

**前端**：刷新时走 API 查询而非依赖 SSE 回放

```typescript
// hooks/useTaskResume.ts
async function resumeTask(taskId: string) {
    // 1. 查询任务最新状态
    const task = await api.getTask(taskId);

    if (task.status === "completed" || task.status === "failed") {
        // 2. 已完成：加载历史 cards（确定性渲染）
        const cards = await api.getCardReplay(taskId);
        store.applyHistoryCards(cards);
    } else if (task.status === "running") {
        // 3. 运行中：重新连接 SSE
        await startStream(taskId);
    }
}
```

### 4. Card Replay API（确定性历史渲染）

```python
# backend/api/v1/endpoints/tasks.py
@router.get("/tasks/{task_id}/card-replay")
async def card_replay(task_id: str):
    """从数据库加载任务事件，重建 card 状态"""
    events = await event_repo.get_events_for_task(task_id)

    # 去重防御（即使有 DB 唯一约束，仍做防御性去重）
    seen = set()
    unique_events = []
    for e in events:
        if e.dedup_key not in seen:
            seen.add(e.dedup_key)
            unique_events.append(e)
        else:
            logger.warning(f"Duplicate event in replay: {e.dedup_key}")

    cards = CardAssembler().build_cards(unique_events)
    return cards
```

### 5. SSE 终态时的 UI Override

```typescript
// 后端确认任务已完成，但前端可能没收到 CONCLUSION 事件
if (backendStatus === "completed" && frontendStillThinking) {
    // 强制切换到完成状态
    store.overrideTaskStatus(taskId, "completed");
}
```

## SSE 生命周期图

```text
前端                          后端
  │                            │
  ├── POST /tasks ────────────►│ 创建任务，返回 task_id
  │                            │ 加入队列
  │                            │
  ├── GET /stream?ticket=xxx ─►│ 开始 SSE 连接
  │◄── event: status ──────────│ 推送状态
  │◄── event: progress ────────│ 推送进度
  │◄── : heartbeat ────────────│ 心跳（空闲时每 15s）
  │                            │
  │    [连接中断]               │
  │                            ├── finally: 释放锁、更新状态
  │                            │
  ├── GET /tasks/{id} ────────►│ 查询最新状态
  │◄── {status: "running"} ────│
  │                            │
  ├── GET /stream?ticket=yyy ─►│ 重新连接 SSE
  │◄── event: conclusion ─────│ 完成事件
  │                            │
  ├── GET /card-replay ───────►│ 获取完整历史
  │◄── [cards] ────────────────│ 确定性渲染
```

## 效果

- SSE 连接在长时间计算期间不再被 proxy 断开
- 双流竞争导致的重复事件和数据损坏完全消除
- 页面刷新后能正确恢复到任务当前状态
- 事件丢失不再导致 UI 永远转圈
