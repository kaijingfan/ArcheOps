# 示例：SSE 连接管理器测试

## 问题

SSE 连接管理器是前端最复杂的状态管理组件之一——需要处理连接幂等、引用计数、cursor 持久化、错误恢复，bug 极难通过手动测试发现。典型问题包括：

1. **连接幂等失败**：React Strict Mode 或快速重复操作导致同一任务建立多个 EventSource，事件重复处理
2. **TOCTOU 竞争**：连接状态检查和设置之间有异步间隙，并发 connect() 绕过 guard
3. **引用计数泄漏**：组件卸载时忘记 release，EventSource 永远不关闭
4. **Cursor 过期**：离线太久后恢复，拿着过期 cursor 续流导致数据断层
5. **错误无反馈**：SSE 断连后前端无任何 UI 提示，用户以为还在加载

这些问题的共同特点是：**手动测试几乎不可能覆盖**——需要精确控制时序、并发、时间流逝。单元测试是唯一可靠手段。

## 测试模式 1: MockEventSource

在 jsdom 环境中，`EventSource` 不存在。需要手动构造一个 Mock 类来模拟浏览器行为：

```typescript
// sseManager.test.ts

class MockEventSource {
  url: string;
  close = vi.fn();
  listeners = new Map<string, Set<Function>>();
  onerror: ((ev: Event) => void) | null = null;

  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSED = 2;
  readonly CONNECTING = 0;
  readonly OPEN = 1;
  readonly CLOSED = 2;
  readyState = 1; // 默认 OPEN
  withCredentials = false;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onopen: ((ev: Event) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    mockEventSourceInstances.push(this); // 追踪所有创建的实例
  }

  addEventListener(type: string, listener: Function) {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(listener);
  }

  removeEventListener(type: string, listener: Function) {
    this.listeners.get(type)?.delete(listener);
  }

  dispatchEvent(event: Event): boolean {
    const listeners = this.listeners.get(event.type);
    if (listeners) {
      for (const fn of listeners) fn(event);
    }
    return true;
  }
}

// 替换全局 EventSource
globalThis.EventSource = MockEventSource;
```

**核心思路**：用 `mockEventSourceInstances` 数组追踪所有被 `new` 出来的实例，测试中通过 `mockEventSourceInstances.length` 断言连接数量，通过 `dispatchEvent` 模拟服务端推送。

## 测试模式 2: 连接幂等

同一 taskId 调用 `connect()` 两次，只应创建一个 EventSource：

```typescript
describe('connection idempotency', () => {
  it('same taskId connect() x2 creates only 1 EventSource', async () => {
    const mgr = createManager();
    const opts = defaultConnectOpts();

    // 并发触发两次 connect
    const p1 = mgr.connect('task_1', opts);
    const p2 = mgr.connect('task_1', opts);
    await Promise.all([p1, p2]);

    // 只应创建 1 个 EventSource
    expect(mockEventSourceInstances).toHaveLength(1);
    mgr._reset();
  });
});
```

**测试价值**：在 React Strict Mode 下，`useEffect` 会执行两次。如果没有幂等保护，每次 mount 都会新建 EventSource，导致同一个事件被处理两次。这个测试确保 `connect()` 内部有 "已连接就跳过" 的 guard。

## 测试模式 3: 状态机 Guard

`connecting` 状态（ticket 获取的异步窗口期间）必须阻止第二次 `connect()`：

```typescript
describe('state machine guard', () => {
  it('connecting state blocks second connect()', async () => {
    const mgr = createManager();
    const opts = defaultConnectOpts();

    // 启动 connect（ticket 获取期间处于 'connecting' 状态）
    const connectPromise = mgr.connect('task_1', opts);

    // 同步检查：状态必须已经是 'connecting'
    expect(mgr.getConnectionState('task_1')).toBe('connecting');

    // 第二次 connect 应该是 no-op
    await mgr.connect('task_1', opts);

    await connectPromise;
    expect(mockEventSourceInstances).toHaveLength(1);
    mgr._reset();
  });
});
```

**测试价值**：这是 TOCTOU（Time-of-check to time-of-use）防御测试。关键在于 `connect()` 必须在 **第一个 `await` 之前** 同步设置状态为 `connecting`，否则两个并发调用都会通过 "idle" 检查。测试故意不 `await` 第一个 `connect()`，然后同步断言状态已切换。

## 测试模式 4: 引用计数

`acquire/release` 实现引用计数，只有最后一个 release 才真正断开连接：

```typescript
describe('ref-count cleanup', () => {
  it('only last release() triggers disconnectAll', async () => {
    const mgr = createManager();
    const opts = defaultConnectOpts();
    await mgr.connect('task_1', opts);

    mgr.acquire(); // refCount = 1
    mgr.acquire(); // refCount = 2

    mgr.release(); // refCount = 1 — 不应断开
    expect(mgr.getConnectionState('task_1')).toBe('connected');

    mgr.release(); // refCount = 0 — 应断开
    expect(mgr.getConnectionState('task_1')).toBe('idle');
    mgr._reset();
  });
});
```

**测试价值**：多个 React 组件可能共享同一个 SSE 连接（如侧边栏和主面板）。引用计数确保只有最后一个使用者卸载时才关闭连接。如果计数逻辑有 bug，要么连接提前关闭（其他组件收不到事件），要么永远不关闭（资源泄漏）。

## 测试模式 5: Cursor TTL

cursor 保存带时间戳，超过 7 天的 cursor 过期后返回 `null`，触发全量重新加载：

```typescript
describe('cursor TTL', () => {
  it('expired cursor returns null', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-02-10T00:00:00Z'));

    const mgr = createManager();
    mgr.saveSequenceCursor('task_ttl', 50);

    // 前进 8 天（超过 7 天 TTL）
    vi.advanceTimersByTime(8 * 24 * 60 * 60 * 1000);
    expect(mgr.getSequenceCursor('task_ttl')).toBeNull();

    vi.useRealTimers();
  });

  it('cursor within TTL is returned', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-02-10T00:00:00Z'));

    const mgr = createManager();
    mgr.saveSequenceCursor('task_ok', 75);

    // 前进 6 天（在 TTL 内）
    vi.advanceTimersByTime(6 * 24 * 60 * 60 * 1000);
    expect(mgr.getSequenceCursor('task_ok')).toBe(75);

    vi.useRealTimers();
  });
});
```

**测试价值**：cursor 用于 SSE 断连重连后的增量续流。如果 cursor 过期了但仍被使用，后端可能返回不完整数据（中间事件已被清理）。`vi.useFakeTimers()` + `vi.advanceTimersByTime()` 是测试时间相关逻辑的标准手法——无需真的等 7 天。

## 测试模式 6: 错误卡片合成

SSE 错误事件触发合成错误卡片，确保用户在 UI 上看到明确的错误反馈：

```typescript
describe('attachListeners card cleanup', () => {
  it('error event preserves existing card states', () => {
    const mgr = createManager();
    const es = createMockES();

    mgr.attachListeners({
      eventSource: es,
      taskId: 'task_1',
      conversationId: 'conv_1',
      setStreamingTask: vi.fn(),
      setStreamError: vi.fn(),
    });

    // 先种下一些已有卡片
    seedCards('conv_1');
    expect(hasCards('conv_1')).toBe(true);

    // 模拟 SSE error 事件
    es.dispatchEvent(new Event('error'));

    // 已有卡片不应被清除
    expect(hasCards('conv_1')).toBe(true);
  });
});
```

**测试价值**：SSE 断连时的错误处理需要同时做两件事：(1) 通过 `setStreamError` 设置错误状态供 UI 展示错误横幅；(2) 通过 `synthesizeErrorCardIfNeeded` 合成一张错误卡片插入卡片流（用确定性 cardId `__synthetic_error_{taskId}` 保证幂等）。测试验证错误处理不会误清已有卡片状态。

生产实现中，合成错误卡片的关键设计：

```typescript
// sseManager.ts — 合成错误卡片的核心逻辑
const SYNTHETIC_ERROR_PREFIX = '__synthetic_error_';

private synthesizeErrorCardIfNeeded(
  conversationId: string, taskId: string, reason?: string
): void {
  const store = useAppStore.getState();
  const convCards = store.cardStates[conversationId] || {};

  // 幂等检查：已有错误卡片就不重复创建
  const hasFailureCard = Object.values(convCards).some(
    (c) => c.taskId === taskId &&
      (c.cardType === 'error' ||
       (c.cardType === 'conclusion' && c.cardStatus === 'failed'))
  );

  if (!hasFailureCard) {
    store.applyCardDelta(conversationId, {
      cardId: `${SYNTHETIC_ERROR_PREFIX}${taskId}`,
      taskId,
      op: 'card.upsert',
      seq: Number.MAX_SAFE_INTEGER - 1, // 排在所有真实卡片之后
      ts: Date.now(),
      patch: { cardType: 'error', textDelta: reason },
    });
  }
}
```

## 适用场景

- 任何使用 SSE / WebSocket 做实时推送的前端应用
- 需要管理多连接生命周期的场景（多会话、多任务并行）
- 需要断连恢复和增量续流的长连接系统
- 前端状态机复杂度高、手动测试成本远高于自动化测试的组件

> 参见 [conditional-sse.md](../conditional-sse.md)。
