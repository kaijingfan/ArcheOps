# 技术栈特定检查：FastAPI + Next.js 测试体系（pytest + Vitest + Playwright）

> 当服务使用 Python FastAPI 后端 + Next.js 前端时，以下测试实践适用。
> 这些是通用 [audit-checklist.md](audit-checklist.md) 的补充，不是替代。

---

## pytest 后端

### 配置

- [ ] pyproject.toml 中配置了 `testpaths`、`norecursedirs`？
- [ ] 是否定义了 marker？（unit、integration、slow、real_network）
- [ ] asyncio_mode 是否配置？（`auto` 或 `strict`）

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
norecursedirs = ["vendor", "node_modules"]
markers = [
    "slow: tests that take > 5s",
    "real_network: tests requiring external services",
]
```

### conftest 设计

- [ ] 是否有层级化的 conftest？（根级 + 子目录级）
- [ ] Session 级 fixture 用于共享昂贵资源？（DB engine、seed data）
- [ ] Function 级 fixture 用于测试隔离？（DB session + rollback）
- [ ] autouse fixture 用于全局设置？（DI override、环境变量）

```python
@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine("sqlite:///test.db")
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()

@pytest.fixture
def test_db_session(test_session_factory):
    session = test_session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

@pytest.fixture(autouse=True)
def override_get_db(test_engine, monkeypatch):
    """全局替换 FastAPI 的数据库依赖注入"""
    from app.main import app
    from app.db.mysql import get_db
    app.dependency_overrides[get_db] = _get_test_db
    yield
    app.dependency_overrides.pop(get_db, None)
```

> 参见 [examples/fixture-hierarchy.md](examples/fixture-hierarchy.md)。

### FastAPI TestClient

- [ ] 使用 `TestClient(app)` 而非直接调用函数？
- [ ] dependency_overrides 在 autouse fixture 中设置？
- [ ] TestClient 在 context manager 中使用？（`with TestClient(app) as client:`）

### 数据库测试

- [ ] 使用 SQLite 做测试，与生产 MySQL/PostgreSQL 的行为差异是否了解？
- [ ] Foreign key 在 SQLite 中是否显式开启？（`PRAGMA foreign_keys=ON`）
- [ ] 每个测试是否有独立的 DB session？（不共享事务状态）
- [ ] seed data 在 session 级只执行一次？

### Redis 测试

- [ ] 使用 fakeredis 而非连接真实 Redis？
- [ ] FakeServer 是否用于隔离不同的 fakeredis 客户端？
- [ ] Lua 脚本（EVAL）测试是否引入了 lupa 依赖？

```python
@pytest.fixture
def fake_redis_client():
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server, decode_responses=True)
    yield client
    client.close()
```

### 异步测试

- [ ] 异步测试使用 `@pytest.mark.asyncio` 标记？
- [ ] AsyncMock 用于模拟异步函数？
- [ ] 异步 fixture 使用 `@pytest_asyncio.fixture`？

```python
@pytest.mark.asyncio
async def test_concurrent_operations():
    results = await asyncio.gather(
        operation_a(),
        operation_b(),
    )
    assert len(results) == 2
```

---

## Vitest 前端

### 配置

- [ ] vitest.config.mts 配置了 jsdom 环境？
- [ ] setupFiles 指向全局 mock 文件？
- [ ] path alias（`@/`）与 tsconfig 一致？

```typescript
// vitest.config.mts
export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['./src/test/setup.ts'],
  },
});
```

### 全局 Mock 收敛

- [ ] i18n（next-intl）在 setup.ts 中统一 mock？
- [ ] 浏览器 API（matchMedia、ResizeObserver、scrollIntoView）统一 mock？
- [ ] 单测文件只关注业务逻辑 mock，不重复框架 mock？

```typescript
// src/test/setup.ts
vi.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'zh',
}));

Object.defineProperty(window, 'matchMedia', {
  value: vi.fn().mockImplementation(query => ({
    matches: false, media: query, addListener: vi.fn(), removeListener: vi.fn(),
  })),
});
```

> 参见 [examples/sse-connection-testing.md](examples/sse-connection-testing.md)。

### 组件测试

- [ ] 使用 React Testing Library 测试用户行为而非实现细节？
- [ ] render + fireEvent/userEvent 而非直接操作 DOM？
- [ ] 断言用 `getByRole`、`getByText` 而非 CSS 选择器？

### 状态管理测试

- [ ] zustand store 测试用 `setState` / `getState` 直接操作？
- [ ] reducer 作为纯函数独立测试？
- [ ] 幂等性测试：相同输入相同输出？（reference equality check）

```typescript
describe('cardReducer', () => {
  it('no-op delta returns same reference', () => {
    const initial = makeState();
    const result = reduceCardDelta(initial, emptyDelta);
    expect(result).toBe(initial); // identity check
  });
});
```

### 测试放置

- [ ] 简单工具函数：源码同级（`store.test.ts`）
- [ ] 组件测试：`__tests__/` 目录
- [ ] 统一选择一种风格并保持一致

---

## Playwright E2E

### 配置

- [ ] playwright.config.ts 配置了 webServer？（自动启动后端 + 前端）
- [ ] 测试环境通过环境变量切换到 mock 模式？
- [ ] trace / screenshot / video 在失败时自动捕获？

```typescript
// playwright.config.ts
webServer: [
  {
    command: 'cd backend && uv run uvicorn app.main:app --port 8000',
    url: 'http://localhost:8000/api/v1/health',
    env: {
      CHATFOLD_USE_MEMORY_STORE: 'true',
      CHATFOLD_REDIS_TYPE: 'fake',
      USE_MOCK_NANOCC: 'true',
    },
  },
  {
    command: 'cd web && npm run dev',
    url: 'http://localhost:3000',
  },
],
```

> 参见 [examples/e2e-environment-isolation.md](examples/e2e-environment-isolation.md)。

### Mock 后端

- [ ] 外部服务通过环境变量切换到 mock 模式？
- [ ] Mock 数据使用真实格式的 fixture 文件？（JSONL、JSON）
- [ ] Mock 延迟可配置？（避免 E2E 要么太快要么太慢）

### Helper 模式

- [ ] 认证 helper（注册 + 登录 + 获取 token）封装为可复用函数？
- [ ] localStorage 操作封装？（get / set / clear）
- [ ] 等待模式使用 `waitForSelector` / `waitForURL` 而非 `sleep`？

### 执行策略

- [ ] workers 数量是否合理？（E2E 通常 1 或少量并行）
- [ ] CI 上有 retry？（`retries: 2` 处理基础设施抖动）
- [ ] `forbidOnly: true` 在 CI 上防止 `test.only` 遗留？
