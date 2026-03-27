# 示例：E2E 环境隔离 — 环境变量驱动的 Mock 切换

## 问题

E2E 测试需要完整的后端 + 前端环境，但不能依赖真实的外部服务（LLM API、对象存储、计算服务等），否则：

```text
1. 不稳定 — 外部服务超时、限流、临时故障都会导致测试失败
2. 不可复现 — LLM 每次返回不同结果，断言无法写死
3. 成本高 — 每跑一次 E2E 都消耗 API 额度
4. 慢 — 真实计算可能需要几分钟，E2E 不能等那么久
```

## 方案：环境变量驱动的 Mock 切换

核心思路：通过环境变量控制后端使用 Mock 实现，**不改一行业务代码**，不用 `if/else` 分支。

---

### 模式 1：双服务编排

`playwright.config.ts` 的 `webServer` 配置同时启动 backend 和 frontend，并注入 Mock 环境变量：

```typescript
// playwright.config.ts
export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: process.env.CI ? 1 : 1,  // 单 worker，避免并发干扰

  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },

  webServer: [
    {
      // 后端：注入全套 Mock 环境变量
      command: 'cd backend && uv run uvicorn app.main:app --reload --port 8000',
      url: 'http://localhost:8000/api/v1/health',
      reuseExistingServer: !process.env.CI,
      timeout: 120 * 1000,
      env: {
        CHATFOLD_USE_MEMORY_STORE: 'true',
        CHATFOLD_DATABASE_TYPE: 'sqlite',
        CHATFOLD_REDIS_TYPE: 'fake',
        USE_MOCK_NANOCC: 'true',
        MOCK_NANOCC_DATA_PATH: 'backend/tests/fixtures/Mock_CoT.real-session-happy.nanocc.sse.jsonl',
        MOCK_NANOCC_DELAY_MIN: '0.1',
        MOCK_NANOCC_DELAY_MAX: '0.3',
      },
    },
    {
      // 前端：直接启动，无特殊配置
      command: 'cd web && npm run dev',
      url: 'http://localhost:3000',
      reuseExistingServer: !process.env.CI,
      timeout: 120 * 1000,
    },
  ],
});
```

关键点：

- `webServer` 是数组，Playwright 会按顺序启动，等 health check 通过后再跑测试
- `reuseExistingServer: !process.env.CI` — 本地开发时复用已启动的服务，CI 中总是重新启动
- `workers: 1` — E2E 测试涉及共享状态（数据库、Redis），必须串行

---

### 模式 2：环境变量切换 Mock

每个外部依赖都有对应的环境变量来切换 Mock 实现：

```text
┌─────────────────────────────────┬────────────────────────────┬───────────────────────────┐
│ 环境变量                         │ 值                          │ 效果                       │
├─────────────────────────────────┼────────────────────────────┼───────────────────────────┤
│ CHATFOLD_USE_MEMORY_STORE       │ true                       │ 内存存储替代 MySQL          │
│ CHATFOLD_DATABASE_TYPE          │ sqlite                     │ SQLite 替代 MySQL           │
│ CHATFOLD_REDIS_TYPE             │ fake                       │ fakeredis 替代真实 Redis    │
│ USE_MOCK_NANOCC                 │ true                       │ JSONL fixture 替代计算服务   │
│ MOCK_NANOCC_DATA_PATH           │ backend/tests/fixtures/... │ 指定 fixture 文件           │
│ MOCK_NANOCC_DELAY_MIN           │ 0.1                        │ Mock 最小延迟（秒）          │
│ MOCK_NANOCC_DELAY_MAX           │ 0.3                        │ Mock 最大延迟（秒）          │
└─────────────────────────────────┴────────────────────────────┴───────────────────────────┘
```

后端代码中，依赖注入根据环境变量选择实现：

```python
# 依赖注入示例（伪代码）
if os.getenv("CHATFOLD_REDIS_TYPE") == "fake":
    redis = FakeRedis()  # fakeredis 库，内存实现，API 兼容
else:
    redis = Redis(host=REDIS_HOST)
```

这不是 `if/else` 业务分支——这是**工厂模式**，在启动时一次性决定，运行时完全透明。

---

### 模式 3：Fixture 数据驱动

Mock 计算服务使用从真实 session 录制的 JSONL 文件，而不是随机生成的假数据：

```text
backend/tests/fixtures/
  Mock_CoT.real-session-happy.nanocc.sse.jsonl     # 真实 happy path session
  Mock_CoT.minimal-smoke.nanocc.sse.jsonl          # 最小冒烟测试
  Mock_CoT.structure-heavy.nanocc.sse.jsonl        # 结构密集型场景
  Mock_CoT.ordering-challenge.nanocc.sse.jsonl     # 事件顺序挑战
  Mock_CoT.direct-query.nanocc.sse.jsonl           # 直接查询场景
```

每个 fixture 文件包含完整的 SSE 事件流（JSON Lines 格式），格式与真实服务完全一致。不同 fixture 覆盖不同场景：

- **real-session-happy** — 从生产环境录制的正常流程，用于主流程 E2E
- **minimal-smoke** — 最少事件数，用于快速冒烟测试
- **structure-heavy** — 大量结构数据，用于测试渲染性能和正确性
- **ordering-challenge** — 事件乱序场景，用于测试前端排序逻辑

延迟可调：`MOCK_NANOCC_DELAY_MIN/MAX` 控制事件间隔。开发时用 `0.1/0.3`（快），调试时用 `1.0/3.0`（可以肉眼观察）。

---

### 模式 4：失败路径测试

E2E 不只测 happy path，还要覆盖外部服务出错时前端的表现：

```typescript
// TEST-F1：外部服务错误（SSE error event）
test('SSE error event shows error UI and restores input', async ({ page }) => {
  // 注入一个会立即触发 error 事件的 fake EventSource
  await installErrorEventSource(page);
  await mockChatEndpoints(page, { token: 'tok_f1', taskId: 'task_f1', sequence });
  await loginToApp(page);

  await prepareSequence(page, FASTA_SEQ);
  await sendButton(page).click();

  // 断言：错误信息可见
  await expect(page.getByText(/error|错误|unavailable|失败/i).first()).toBeVisible({
    timeout: 5000,
  });
  // 断言：输入恢复，不会卡在永久 loading
  await expect(sendButton(page)).toBeVisible({ timeout: 8000 });
  await expect(page.locator('[class*="animate-spin"]')).toHaveCount(0);
});

// TEST-F2：后端 5xx
test('500 response shows error and allows retry', async ({ page }) => {
  // Mock POST /tasks 返回 500
  await mockTaskCreation500(page);
  await loginToApp(page);

  await prepareSequence(page, FASTA_SEQ);
  await sendButton(page).click();

  await expect(page.getByText(/error|500|failed/i).first()).toBeVisible({ timeout: 5000 });
  await expect(sendButton(page)).toBeVisible({ timeout: 5000 });
});

// TEST-F3：用户主动取消
test('clicking Stop during prediction re-enables the input', async ({ page }) => {
  // 注入慢速 flow，给用户时间点击 Stop
  await installFakeFlow(page, {
    taskId: 'task_f3',
    flow: 'prediction',
    stepIntervalMs: 2000,  // 慢，模拟真实流式传输
  });
  await loginToApp(page);

  await prepareSequence(page, FASTA_SEQ);
  await sendButton(page).click();

  // 等待流式开始，然后点 Stop
  const stopBtn = page.getByRole('button', { name: /stop/i });
  await expect(stopBtn).toBeVisible({ timeout: 3000 });
  await stopBtn.click();

  // 断言：输入恢复
  await expect(sendButton(page)).toBeVisible({ timeout: 8000 });
  await expect(chatInput(page)).toBeEnabled();
});
```

关键点：每个失败路径测试都验证两件事——**错误信息可见** + **UI 恢复可交互**（不会卡死）。

---

### 模式 5：Helper 封装

将重复的 E2E 操作封装为 helper 函数，避免每个 spec 文件重复写登录、状态管理逻辑：

```typescript
// e2e/fixtures/auth.ts

/** 注入 auth 状态到 localStorage，绕过登录表单 */
export async function loginToApp(page: Page, token = 'e2e_token_001') {
  const authState = {
    state: {
      user: { id: 'user_e2e_001', name: 'E2E User', email: 'test@example.com' },
      token,
      isAuthenticated: true,
    },
    version: 0,
  };

  // 在页面 JS 执行前注入 auth 状态
  await page.addInitScript((state) => {
    localStorage.setItem('auth-storage', JSON.stringify(state));
  }, authState);

  await page.goto('/');
  await page.waitForSelector('main textarea', { timeout: 15000 });
}

/** Mock auth API endpoints */
export async function mockAuth(page: Page, token: string) {
  await page.route('**/api/v1/auth/login', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ access_token: token, token_type: 'bearer' }),
    });
  });

  await page.route('**/api/v1/auth/me', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ id: 'user_e2e_001', name: 'E2E User' }),
    });
  });
}

/** Mock 初始数据同步，返回空列表 */
export async function mockEmptySync(page: Page) {
  await page.route('**/api/v1/folders', async (route) => {
    await route.fulfill({ status: 200, body: JSON.stringify([]) });
  });
  await page.route('**/api/v1/conversations', async (route) => {
    await route.fulfill({ status: 200, body: JSON.stringify({ conversations: [] }) });
  });
}
```

关键点：

- `loginToApp` 用 `addInitScript` 注入 localStorage，**绕过登录表单**，避免每个测试都走一遍注册/登录流程
- `mockAuth` / `mockEmptySync` 用 Playwright 的 `page.route` 拦截请求，前端测试无需真实后端
- Helper 函数放在 `e2e/fixtures/` 目录，所有 spec 文件共享

---

## 要点

- **用环境变量，不用 if/else 代码分支** — 工厂模式在启动时决定实现，运行时透明
- **Mock 数据用真实格式，不用随机生成** — 从真实 session 录制 JSONL，保证格式一致性
- **E2E 延迟可调** — 开发时快（0.1s），调试时慢（3s），通过环境变量控制
- **workers: 1 避免并发干扰** — E2E 涉及共享状态，必须串行执行
- **失败路径和 happy path 同等重要** — 验证错误信息可见 + UI 恢复可交互

> 参见 [stack-fastapi-nextjs.md](../stack-fastapi-nextjs.md) Playwright E2E 部分。
