# 条件检查：实时流式通信（SSE / WebSocket）

> 当服务涉及长时间计算 + 实时状态推送时，以下检查项适用。
> 这是通用 [audit-checklist.md](audit-checklist.md) 的补充。

---

## 适用场景

- 后端有长时间运行的任务（> 30 秒），需要实时推送进度
- 使用 Server-Sent Events (SSE) 或 WebSocket 做服务端推送
- 前端需要在断连后恢复到正确状态

## Audit Checklist

### 连接管理

- [ ] SSE/WebSocket 连接是否有心跳保活？（防止 proxy/LB 超时断连）
- [ ] 心跳间隔是否小于反向代理的超时设置？（Nginx 默认 60s）
- [ ] 是否防止同一任务建立多个并发连接？（双流竞争）

### 事件可靠性

- [ ] 事件存储是否有去重机制？（dedup_key + 数据库唯一约束）
- [ ] 事件顺序是否有保证？（序号或时间戳排序）
- [ ] 关键事件（如任务完成）丢失后，前端是否有恢复机制？

### 资源释放

- [ ] SSE 生成器异常退出时是否正确释放资源？（锁、DB session、任务状态）
- [ ] 后端是否在 `finally` 块中处理清理逻辑？
- [ ] 客户端断连是否被正确检测和处理？

### 断连恢复

- [ ] 前端刷新后是否通过 API 查询最新状态？（不依赖 SSE 事件回放）
- [ ] 是否有历史事件回放 API？（card-replay / event-replay）
- [ ] 后端确认任务已完成但前端未收到完成事件时，是否有 override 机制？

## Build Tips

### 心跳实现

```python
async def stream_with_heartbeat(event_gen, interval=15):
    """在事件间隔中插入心跳注释，防止 proxy 超时"""
    import asyncio
    async for event in event_gen:
        yield event
    # 空闲时发送 SSE 注释作为心跳
    yield f": heartbeat {datetime.now().isoformat()}\n\n"
```

### 客户端防双流

```typescript
// 模块级同步锁：覆盖 ticket 获取的异步窗口
const connecting = new Set<string>();
const connections = new Map<string, EventSource>();

async function startStream(taskId: string) {
    if (connecting.has(taskId) || connections.has(taskId)) return;
    connecting.add(taskId);
    try {
        const es = new EventSource(url);
        connections.set(taskId, es);
    } finally {
        connecting.delete(taskId);
    }
}
```

### 断连恢复策略

```text
前端刷新/断连后：
1. GET /tasks/{id}         → 查询任务最新状态
2. 如果 completed/failed   → GET /tasks/{id}/replay → 加载历史事件，确定性渲染
3. 如果 running            → 重新建立 SSE 连接
```

> 完整示例见 [examples/sse-streaming-resilience.md](examples/sse-streaming-resilience.md)。
