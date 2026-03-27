# 示例：分层 Fixture 架构 — 从混乱堆积到结构化管理

## 问题

测试 fixture 无组织地堆积在 `conftest.py` 中，常见症状：

- **fixture 重复定义**：多个 conftest 中定义功能相同的 fixture，改一处漏一处
- **作用域不当**：DB engine 用了 function 级（每个测试重建），或 session 级 fixture 持有可变状态
- **隐式共享状态**：多个测试通过同一个 fixture 共享数据库状态，测试顺序影响结果
- **DI 覆盖散落各处**：每个测试文件都手写 `app.dependency_overrides`，逻辑不一致

后果：

- 测试随机失败（依赖执行顺序）
- 新增测试不知道该用哪个 fixture
- CI 慢（每个测试都重建数据库）
- 改一个 fixture 破坏大量测试

## 方案：分层 Fixture 架构

将 fixture 按生命周期和职责分为四层，每层解决一个明确的问题。

### 层级 1：Session 级 — 共享昂贵资源

整个测试会话只创建/销毁一次，用于数据库引擎、连接池等创建成本高的资源。

```python
# conftest.py

@pytest.fixture(scope="session")
def test_engine():
    """整个会话共享的数据库引擎，只创建一次。"""
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    # SQLite 需要显式开启外键约束
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def test_session_factory(test_engine):
    """Session factory 绑定到测试引擎。"""
    return sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session")
def seed_test_data(test_session_factory):
    """种子数据只加载一次：测试用户、测试项目等基线数据。"""
    session = test_session_factory()
    try:
        existing = session.query(User).filter(User.id == TEST_USER_ID).first()
        if existing is None:
            session.add(User(id=TEST_USER_ID, name="Test User", ...))
            session.add(Project(id=TEST_PROJECT_ID, user_id=TEST_USER_ID, ...))
        session.commit()
    finally:
        session.close()
    yield
```

**关键点**：`scope="session"` 意味着 engine 和种子数据在所有测试之间共享。CI 不必为每个测试重建数据库。

### 层级 2：Function 级 — 每个测试独立

每个测试函数获得独立的 session，测试结束自动 rollback，保证互不影响。

```python
@pytest.fixture
def test_db_session(test_session_factory, seed_test_data) -> Generator[Session, None, None]:
    """每个测试独立的数据库 session，结束后自动 rollback。"""
    session = test_session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
```

**关键点**：依赖 `seed_test_data` 确保种子数据已就位；`rollback()` 让每个测试的写入不会影响下一个测试。

### 层级 3：Autouse — 全局 DI 替换

`autouse=True` 自动应用到所有测试，统一替换 FastAPI 依赖注入和模块级引用，不需要每个测试文件手动 import。

```python
@pytest.fixture(autouse=True)
def override_get_db(test_engine, test_session_factory, seed_test_data, monkeypatch):
    """
    全局替换应用的数据库依赖。autouse=True 自动应用到所有测试。

    Patches:
    - app.dependency_overrides[get_db]  → TestClient 走测试 DB
    - app.db.mysql.SessionLocal         → 直接 import 的代码走测试 DB
    - app.db.mysql.check_connection     → 永远返回 True
    - app.main.init_db                  → 跳过生产初始化
    """
    from app.db.mysql import get_db
    from app.main import app

    def _get_test_db() -> Generator[Session, None, None]:
        session = test_session_factory()
        try:
            yield session
        finally:
            session.close()

    # FastAPI DI 覆盖
    app.dependency_overrides[get_db] = _get_test_db

    # 模块级 monkeypatch：覆盖所有直接 import 的引用
    monkeypatch.setattr("app.db.mysql.engine", test_engine)
    monkeypatch.setattr("app.db.mysql.SessionLocal", test_session_factory)
    monkeypatch.setattr("app.db.mysql.check_connection", lambda: True)
    monkeypatch.setattr("app.main.init_db", lambda: None)

    # 默认走持久化路径
    monkeypatch.setattr("app.settings.settings.use_memory_store", False)

    yield

    app.dependency_overrides.pop(get_db, None)
```

**关键点**：不只覆盖 FastAPI DI（`dependency_overrides`），还要 monkeypatch 模块级引用——很多代码直接 `from app.db.mysql import SessionLocal`，DI 覆盖管不到。

### 层级 4：可选 — 模式切换

显式请求才生效的 fixture，让同一套测试支持不同运行模式。

```python
@pytest.fixture
def memory_store_mode(monkeypatch, override_get_db):
    """
    显式启用内存模式。只有测试函数声明依赖此 fixture 时才生效。

    依赖 override_get_db 确保执行顺序：先设 False，再覆盖为 True。

    Usage:
        def test_redis_only(client, auth_headers, memory_store_mode):
            # 此测试走内存路径，不走 MySQL
            ...
    """
    monkeypatch.setattr("app.settings.settings.use_memory_store", True)
    reset_providers()  # 清除缓存的单例
    yield
    reset_providers()
```

**关键点**：通过 fixture 依赖关系控制执行顺序（`override_get_db` 先把 `use_memory_store` 设为 False，`memory_store_mode` 再覆盖为 True）。不用此 fixture 的测试不受影响。

## 对比：Marker-Based Filtering

另一种常见模式——不是管理 fixture 层级，而是通过 marker 和命令行选项控制哪些测试要跑。

```python
# conftest.py

def pytest_addoption(parser):
    """注册自定义命令行选项。"""
    parser.addoption(
        "--real-tos", action="store_true", default=False,
        help="Run tests against real TOS service (requires TOS_* env vars)",
    )
    parser.addoption(
        "--run-slow", action="store_true", default=False,
        help="Run slow tests that may block without drain_mode",
    )


def pytest_collection_modifyitems(config, items):
    """未传对应 flag 时自动跳过标记的测试。"""
    run_real_tos = config.getoption("--real-tos")
    run_slow = config.getoption("--run-slow")

    skip_real_tos = pytest.mark.skip(reason="need --real-tos option to run")
    skip_slow = pytest.mark.skip(reason="need --run-slow option to run")

    for item in items:
        if not run_real_tos and "real_tos" in item.keywords:
            item.add_marker(skip_real_tos)
        if not run_slow and "slow" in item.keywords:
            item.add_marker(skip_slow)
```

**使用方式**：

```bash
# 默认：只跑快速单元测试
pytest

# 包含需要真实外部服务的测试
pytest --real-tos

# 包含慢测试
pytest --run-slow
```

这种模式适合区分"默认要跑的测试"和"需要特定环境/资源的测试"，与分层 fixture 互补。

## 要点

- **Session 级**用于创建/销毁成本高的资源（DB engine、种子数据），避免每个测试重建
- **Function 级**保证每个测试独立（独立 session + 自动 rollback），消除测试间状态泄漏
- **Autouse** 避免每个测试文件手动 import DI 覆盖，减少遗漏和不一致
- **可选 fixture** 让同一个 test suite 支持不同测试模式，不需要维护多套 conftest
- **Marker-based filtering** 和分层 fixture 互补——fixture 管"怎么设置环境"，marker 管"跑不跑这个测试"

> 参见 [audit-checklist.md](../audit-checklist.md) P1 Fixture 质量、[build-tips.md](../build-tips.md) §4。
