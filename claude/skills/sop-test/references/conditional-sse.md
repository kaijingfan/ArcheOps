# 条件检查：实时流式通信（SSE / WebSocket）测试

> 当服务涉及 SSE/WebSocket 实时推送时，以下测试检查项适用。
> 这是通用 [audit-checklist.md](audit-checklist.md) 的补充。

---

## 适用场景

- 后端有长时间运行的任务（> 30 秒），通过 SSE 推送进度
- 前端需要管理 SSE 连接生命周期（建立、心跳、断连、恢复）
- 多个组件订阅同一个事件流

## Audit Checklist

### 连接管理测试

- [ ] 连接幂等性是否有测试？（同一 taskId 重复 connect → 只建立一个连接）
- [ ] 状态机 guard 是否有测试？（connecting 状态阻止第二次 connect）
- [ ] 引用计数是否有测试？（只有最后一个 release 触发断连）
- [ ] 连接创建和销毁是否有资源泄漏检测？

### 事件可靠性测试

- [ ] 事件顺序是否有测试？（所有事件按序号/时间戳排序）
- [ ] 事件去重是否有测试？（dedup_key + 唯一约束）
- [ ] cursor 保存/恢复是否有测试？（断连后从 cursor 继续）
- [ ] cursor TTL 过期是否有测试？（7 天过期 → 重新全量加载）

### 心跳测试

- [ ] 心跳间隔是否有测试？（心跳 < proxy 超时）
- [ ] 空闲期间心跳注释是否正确发送？
- [ ] 任务结束后心跳是否停止？

### 错误处理测试

- [ ] SSE error event 是否触发正确的 UI 反馈？
- [ ] 错误后输入框是否恢复可用状态？（不卡在 loading）
- [ ] 后端异常退出是否正确释放资源？（锁、DB session、任务状态）

### 断连恢复测试

- [ ] 页面刷新后是否通过 API 查询最新状态？（不依赖事件回放）
- [ ] 运行中任务是否自动重新建立 SSE 连接？
- [ ] 已完成任务是否通过 replay API 加载历史事件？
- [ ] 后端确认完成但前端未收到完成事件时，是否有 override 机制？

### 防双流测试

- [ ] 同一任务的并发 connect 是否被阻止？
- [ ] connecting 集合（同步锁）是否正确管理？

## Build Tips

### 前端 SSE 管理器单测

```typescript
// MockEventSource 示例
class MockEventSource {
  onmessage: ((e: MessageEvent) => void) | null = null;
  onerror: ((e: Event) => void) | null = null;
  readyState = 0;
  close = vi.fn();

  simulateMessage(data: string) {
    this.readyState = 1;
    this.onmessage?.(new MessageEvent('message', { data }));
  }
  simulateError() {
    this.onerror?.(new Event('error'));
  }
}

// 连接幂等测试
it('same taskId connect twice creates one EventSource', () => {
  const mgr = createSSEManager();
  mgr.connect('task_1');
  mgr.connect('task_1');
  expect(MockEventSource).toHaveBeenCalledTimes(1);
});

// 引用计数测试
it('only last release triggers disconnect', () => {
  const mgr = createSSEManager();
  mgr.connect('task_1'); // ref = 1
  mgr.subscribe('task_1'); // ref = 2
  mgr.release('task_1'); // ref = 1, still connected
  expect(mockES.close).not.toHaveBeenCalled();
  mgr.release('task_1'); // ref = 0, disconnect
  expect(mockES.close).toHaveBeenCalled();
});
```

### 后端 SSE 生成器测试

```python
@pytest.mark.asyncio
async def test_sse_heartbeat_injected():
    """事件间隔超过阈值时应插入心跳"""
    events = []
    async for event in stream_with_heartbeat(slow_event_source(), interval=1):
        events.append(event)
        if len(events) >= 3:
            break
    heartbeats = [e for e in events if e.startswith(": heartbeat")]
    assert len(heartbeats) >= 1
```

### E2E 流式测试

```typescript
// Playwright: 测试 SSE 错误恢复
test('SSE error shows error message and recovers input', async ({ page }) => {
  // Trigger task that will produce SSE error
  await page.fill('[data-testid="chat-input"]', 'test query');
  await page.click('[data-testid="submit-btn"]');

  // Wait for error display
  await expect(page.getByText(/error|failed/i)).toBeVisible({ timeout: 30000 });

  // Verify input is usable again
  await expect(page.locator('[data-testid="chat-input"]')).toBeEnabled();
});
```

> 完整示例见 [examples/sse-connection-testing.md](examples/sse-connection-testing.md)、[examples/e2e-environment-isolation.md](examples/e2e-environment-isolation.md)。
