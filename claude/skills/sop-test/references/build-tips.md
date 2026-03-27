# Test Build Tips

> 按优先级排列：先满足测试门槛，再补工程基线，最后按需提升成熟度。
> 技术栈特定建议见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)。
> 代码示例以 Python (pytest) 和 TypeScript (Vitest) 为主，但模式适用于任何语言。

---

## 1. 上线前测试底线

以下是服务上线前的**硬性要求**，不满足任何一项都不该部署到生产：

- [ ] 核心业务逻辑有单元测试
- [ ] 认证流程有自动化测试（不能 skip，不能只测 happy path）
- [ ] API 端点覆盖主要错误码（401/403/404/500）
- [ ] 输入校验边界有测试（空值、越界、非法字符）
- [ ] 一条命令跑全部测试（不依赖外部服务）
- [ ] 数据库测试有隔离策略（rollback / 临时 DB）
- [ ] 测试代码中没有真实密码或 API Key

## 2. 测试分层策略

三层金字塔，越往下越多、越快、越便宜：

- **Unit**：纯业务逻辑，无 I/O，快速反馈。占比最大。
- **Integration**：数据访问、外部服务边界、API 处理链路。中等规模。
- **E2E**：仅覆盖关键用户旅程。数量最少，维护成本最高。

推荐的目录结构：

```text
tests/
├── unit/           # 纯逻辑，无 I/O，< 1 秒
├── integration/    # DB、Redis、API 边界
├── e2e/            # 关键用户流程
└── fixtures/       # 共享测试数据
```

关键原则：当一个 bug 可以用 unit test 覆盖时，不要用 integration test；当可以用 integration test 覆盖时，不要用 E2E。

## 3. 测试环境搭建

### 数据库隔离

**方案一：事务回滚**（推荐，最快）

```python
@pytest.fixture
def db_session(engine):
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()
```

**方案二：临时 SQLite**（无需外部依赖）

```python
@pytest.fixture(scope="session")
def engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
```

**方案三：容器化**（最接近生产）

使用 `testcontainers` 为每次测试会话启动临时 Postgres/Redis 实例，CI 环境兼容性最好。

### Redis Mock

```python
import fakeredis

@pytest.fixture
def redis_client():
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server)
    yield client
    client.flushall()
```

### 外部服务

- Stub 文件：将外部 API 的响应保存为 JSON fixture，测试时直接加载
- Mock server：用 `responses` 或 `httpx_mock` 拦截 HTTP 调用
- 环境变量开关：`USE_MOCK_LLM=true` 切换到本地 mock 实现

> 参见 [examples/fixture-hierarchy.md](examples/fixture-hierarchy.md)、[examples/e2e-environment-isolation.md](examples/e2e-environment-isolation.md)。

## 4. Fixture 设计

Scope 层次：

- `session`：引擎创建、种子数据加载（整个测试会话共享）
- `function`：DB session + 自动回滚（每个测试独立）

设计原则：

- Autouse 用于全局设置（DI override、环境变量配置）
- 可选 fixture 做模式切换（如 `memory_store_mode`）
- 使用 data builder / factory 函数构造测试数据，不要到处写原始字典
- 清理逻辑用 `yield` + `finally`，不要用 teardown 函数

```python
# Data builder 示例
def make_user(**overrides):
    defaults = {"email": "test@example.com", "name": "Test User", "role": "viewer"}
    return User(**(defaults | overrides))

# Fixture 示例
@pytest.fixture
def admin_user(db_session):
    user = make_user(role="admin")
    db_session.add(user)
    db_session.flush()
    yield user
```

> 参见 [examples/fixture-hierarchy.md](examples/fixture-hierarchy.md)。

## 5. Mock 策略

**在 I/O 边界 mock，不要在业务逻辑内部 mock。**

- Mock 必须匹配真实对象的接口（用 `spec=True` 或 `create_autospec`）
- 不需要 mock 的场景：纯函数、数据模型、简单转换
- SDK stub 模式：用轻量 dataclass stub + `sys.modules` 注入，避免 CI 安装重量级 SDK

```python
# 好：在 I/O 边界 mock
def test_task_creation(db_session, monkeypatch):
    monkeypatch.setattr("app.services.llm_client.complete", lambda prompt: "mocked response")
    result = create_task(db_session, query="test query")
    assert result.status == "completed"

# 坏：mock 内部实现细节
def test_task_creation_bad(monkeypatch):
    monkeypatch.setattr("app.domain.task._validate_query", lambda q: True)  # 不要这样做
```

> 参见 [examples/sdk-stubs-for-isolation.md](examples/sdk-stubs-for-isolation.md)。

## 6. 认证测试

认证是安全底线，必须覆盖所有路径，不只是 happy path：

```python
# Happy path
def test_login_success(client):
    response = client.post("/api/v1/auth/login", json={"email": "...", "password": "..."})
    assert response.status_code == 200
    assert "access_token" in response.json()

# Token expired
def test_expired_token_returns_401(client):
    expired_token = create_access_token(data={"sub": "user_1"}, expires_delta=timedelta(seconds=-1))
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401

# Missing header
def test_missing_auth_header_returns_401(client):
    response = client.get("/api/v1/users/me")
    assert response.status_code == 401

# Invalid token
def test_invalid_token_returns_401(client):
    response = client.get("/api/v1/users/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert response.status_code == 401
```

## 7. API 错误测试

系统化覆盖所有端点的错误码——列出 端点 × 预期错误码 矩阵，用参数化测试批量覆盖：

```python
@pytest.mark.parametrize("endpoint,method,expected_status", [
    ("/api/v1/tasks/nonexistent", "GET", 404),
    ("/api/v1/tasks", "POST", 422),  # missing required fields
])
def test_error_responses(client, auth_headers, endpoint, method, expected_status):
    response = getattr(client, method)(endpoint, headers=auth_headers)
    assert response.status_code == expected_status
    body = response.json()
    assert "error" in body  # consistent error schema
```

要点：

- 每个端点至少覆盖 401（未认证）、403（无权限）、404（不存在）、422（参数错误）
- 错误响应必须有统一的 schema（`{"error": "...", "message": "..."}`）
- 不要只测 happy path 的 200，错误路径才是生产事故的主要来源

## 8. 负面路径测试

模拟外部依赖故障，验证服务的降级能力：

```python
def test_redis_timeout_graceful_degradation(client, monkeypatch):
    monkeypatch.setattr("app.cache.redis_client.get", Mock(side_effect=ConnectionError))
    response = client.get("/api/v1/tasks/task_1")
    assert response.status_code == 200  # falls back, doesn't crash
```

必须覆盖的负面场景：

- 部分依赖失败（Redis 不可用但 DB 正常）
- 超时注入（外部 API 响应慢）
- 畸形输入（非法 JSON、超长字符串、特殊字符）
- 并发冲突（同一资源同时写入）

## 9. 测试命名与组织

命名规范：`test_<action>_<condition>_<expected>`

```python
# 好
def test_login_with_expired_token_returns_401(): ...
def test_create_task_with_empty_query_returns_422(): ...

# 坏
def test_login_error(): ...      # 什么 error？
def test_task_creation(): ...    # 期望什么结果？
```

组织原则：

- 按功能分组：`TestUserAuth`、`TestTaskLifecycle`
- 文件超过 500 行考虑拆分
- 测试目录结构与源码目录保持平行

## 10. CI 集成

### 最小 CI 配置

```yaml
test:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4
    - run: uv run pytest tests/ -q --tb=short
```

### 门禁规则

- 测试失败 **阻断合并**，不允许手动 bypass
- PR 必须通过所有测试才能 merge

### 覆盖率

```bash
pytest --cov=app --cov-report=xml
```

- 关注增量覆盖率（新代码覆盖率），不要只看全局数字
- 覆盖率不是目标，是发现盲区的工具

### 并行化

将 lint、type-check、test 拆成独立 job 并行执行，缩短 CI 时间。

---

## 条件触发建议

以下建议在特定场景下适用，不是所有服务都需要：

| 场景 | 参考文档 |
|------|---------|
| 涉及 SSE/WebSocket 推送 | [conditional-sse.md](conditional-sse.md) |
| 涉及分布式锁 / 并发控制 | [conditional-concurrency.md](conditional-concurrency.md) |
| 使用 FastAPI + Next.js | [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md) |
| 涉及状态机 | [examples/state-machine-testing.md](examples/state-machine-testing.md) |
| 涉及 DAG/工作流 | [examples/dag-executor-testing.md](examples/dag-executor-testing.md) |
| 涉及监控系统 | [examples/monitoring-test-patterns.md](examples/monitoring-test-patterns.md) |

## 11. AI/Science 服务测试补充

- **Golden dataset**：准备代表性输入 + 预期输出，版本化管理，作为回归基线
- **Schema 校验**：对生成产物做结构校验（不只是"返回了东西"，而是"返回了符合 schema 的东西"）
- **Drift 检测**：质量指标不能无声退化——设置阈值，低于阈值自动告警
- **成本追踪**：LLM token 用量、单次请求计算时间，测试中也要感知
- **长计算路径**：超时和部分失败必须有测试覆盖，不能假设计算总会成功
