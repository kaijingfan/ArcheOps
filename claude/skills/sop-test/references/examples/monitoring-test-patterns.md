# 示例：监控系统（APM/Metrics）测试模式

## 问题

监控系统的测试和普通业务逻辑测试有本质区别：监控数据的最终目的地是外部平台（APMplus、Datadog、Prometheus 等），不是函数返回值。你没法简单地 `assert result == expected`——数据被序列化、批量导出、经过网络发到远端。

很多团队因此完全跳过监控测试，结果上线后才发现：

- 指标名拼错了，dashboard 上看不到数据
- Counter 的 tag 维度漏了，无法按来源筛选
- Trace context 没注入，日志和链路关联不上
- 批量导出配置有误，数据根本没发出去

这些问题在开发环境很难发现——因为没人去外部平台确认过。

## 模式 1: Fixture 生命周期管理

监控系统有全局状态（provider 实例、reporter 缓存、meter 配置），测试之间必须隔离。核心思路：**每个测试前重置状态，测试后清理资源**。

```python
# conftest.py — 监控测试的 session 级别配置

TEST_RUN_ID = os.getenv("TEST_RUN_ID", uuid.uuid4().hex[:8])
TEST_SERVICE_NAME = f"myservice-test-{TEST_RUN_ID}"

@pytest.fixture
def monitoring_session(apmplus_config):
    """
    初始化 → yield → shutdown，保证每个测试的监控状态干净。
    """
    # 1. 重置已有状态
    ProviderFactory.reset()
    monitor._initialized = False
    monitor._reporters.clear()

    # 2. 用测试配置初始化
    try:
        monitor.initialize(apmplus_config)
        yield
    finally:
        # 3. 清理
        try:
            monitor.shutdown()
        except Exception:
            pass
        ProviderFactory.reset()
        monitor._initialized = False
        monitor._reporters.clear()
```

关键点：

- `TEST_RUN_ID` 用 UUID 生成唯一标识，方便在外部平台按这个 ID 过滤本次测试的数据
- `TEST_SERVICE_NAME` 带上 run ID，避免和生产数据混在一起
- `finally` 块确保即使测试失败也能清理，不污染后续测试

## 模式 2: Flush-Then-Verify

监控数据通常是**批量导出**的（OpenTelemetry 的 BatchSpanProcessor、BatchLogRecordProcessor 都是攒一批再发）。测试中如果不等 flush 完成就结束，数据可能还在内存里没发出去。

```python
# conftest.py — flush 等待 fixture

@pytest.fixture
def flush_delay():
    """
    提供可配置的 flush 等待。
    批量导出器需要时间把数据发到外部平台。
    """
    def _flush(seconds: float = 2.0):
        time.sleep(seconds)
    return _flush

@pytest.fixture
def async_flush_delay():
    """异步版本，用于 async 测试。"""
    async def _async_flush(seconds: float = 2.0):
        await asyncio.sleep(seconds)
    return _async_flush
```

使用方式：

```python
def test_counter_metric(self, monitoring_session, flush_delay):
    monitor.metrics.counter("request.count", value=1, tags={"endpoint": "/api"})

    # 必须等待 flush——不等的话数据还在 BatchProcessor 的队列里
    flush_delay(3.0)

    # 此时数据已发到外部平台，可以通过手动验证确认
```

关键点：

- 等待时间取决于 `metrics_export_interval` 配置（测试中通常设为 5 秒，等 3 秒足够）
- 这不是"偷懒的 sleep"——这是批量导出的固有特性，不等就测不到

## 模式 3: Reporter 测试

Reporter 负责把结构化事件发到 APM 平台。测试覆盖三个维度：**日志级别**、**trace context 注入**、**多模块隔离**。

### 3a: 不同日志级别

```python
class TestAPMReporter:

    def test_info_report(self, monitoring_session, flush_delay, test_run_id):
        """INFO 级别的 report 能正确发送。"""
        apm = monitor.get_reporter("test.info_report")
        apm.report(
            f"Test INFO report - run_id={test_run_id}",
            level="info",
            test_run_id=test_run_id,
            user_id=123,
            action="test_action",
        )
        flush_delay(3.0)

    def test_error_report_with_exception(self, monitoring_session, flush_delay, test_run_id):
        """ERROR 级别 + 异常堆栈能正确附带。"""
        apm = monitor.get_reporter("test.error_report")
        try:
            raise ValueError(f"Test error for run_id={test_run_id}")
        except ValueError:
            apm.report(
                f"Test ERROR report - run_id={test_run_id}",
                level="error",
                exc_info=True,  # 关键：附带完整堆栈
                error_code="E001",
            )
        flush_delay(3.0)
```

### 3b: Trace Context 自动注入

```python
@pytest.mark.asyncio
async def test_report_within_span_context(self, monitoring_session, async_flush_delay, test_run_id):
    """在 span 内发送的 report 自动携带 trace_id 和 span_id。"""
    apm = monitor.get_reporter("test.span_context")
    span_name = f"test.report_context.{test_run_id}"

    async with monitor.span(span_name) as span:
        span.set_attribute("test.run_id", test_run_id)

        # 这两条 report 会自动注入当前 span 的 trace_id/span_id
        apm.report(f"Report inside span - run_id={test_run_id}", level="info")
        apm.report(f"Another report inside span - run_id={test_run_id}", level="info")

    await async_flush_delay(3.0)
    # 验证点：在 APM 平台上，这两条日志应该能关联到同一条 trace
```

### 3c: 多模块 Reporter 隔离

```python
def test_multiple_reporters(self, monitoring_session, flush_delay, test_run_id):
    """不同模块的 reporter 各自带正确的 module name。"""
    modules = [
        "app.core.search.arxiv",
        "app.core.search.linkedin",
        "app.core.search.wechat",
        "app.features.reports",
    ]
    for module in modules:
        apm = monitor.get_reporter(module)
        apm.report(
            f"Report from {module} - run_id={test_run_id}",
            level="info",
            module=module,
        )
    flush_delay(3.0)
    # 验证点：APM 平台上每条日志的 module 属性应该各不相同
```

## 模式 4: Metrics 测试

Metrics 测试覆盖两类指标原语（Counter、Histogram）和领域便捷方法。

### 4a: Counter — 累加计数 + tag 维度

```python
def test_counter_metric(self, monitoring_session, flush_delay, test_run_id):
    """Counter 按 tag 维度正确累加。"""
    # 基础计数：5 次 value=1
    for i in range(5):
        monitor.metrics.counter(
            "test.counter.basic",
            value=1,
            tags={"test_run_id": test_run_id, "iteration": str(i)},
        )

    # 批量计数：1 次 value=10
    monitor.metrics.counter(
        "test.counter.batch",
        value=10,
        tags={"test_run_id": test_run_id},
    )

    flush_delay(3.0)
    # 验证点：APM 平台上 test.counter.basic 总计 5，test.counter.batch 总计 10
```

### 4b: Histogram — 分布记录

```python
def test_histogram_metric(self, monitoring_session, flush_delay, test_run_id):
    """Histogram 记录值的分布。"""
    values = [0.1, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 5.0, 10.0]
    for value in values:
        monitor.metrics.histogram(
            "test.histogram.duration",
            value=value,
            tags={"test_run_id": test_run_id},
        )
    flush_delay(3.0)
    # 验证点：APM 平台上能看到 p50/p90/p99 分布
```

### 4c: 领域便捷方法

```python
def test_source_fetch_metrics(self, monitoring_session, flush_delay, test_run_id):
    """record_source_fetch 一次调用记录多个相关指标。"""
    for source in ["arxiv", "linkedin", "wechat"]:
        # 成功场景
        monitor.metrics.record_source_fetch(
            source=source, duration=1.5, result_count=25, success=True,
        )
        # 失败场景
        monitor.metrics.record_source_fetch(
            source=source, duration=0.5, result_count=0, success=False,
        )
    flush_delay(3.0)
    # 验证点：source.fetch.duration / source.fetch.count / source.fetch.success 三个指标都有数据

def test_error_counter_metrics(self, monitoring_session, flush_delay, test_run_id):
    """错误计数按 source + error_type 两个维度分类。"""
    error_types = [
        ("arxiv", "api_error"),
        ("linkedin", "search_error"),
        ("wechat", "content_fetch_error"),
    ]
    for source, error_type in error_types:
        monitor.metrics.counter(
            "source.errors.total",
            tags={"source": source, "error_type": error_type, "test_run_id": test_run_id},
        )
    flush_delay(3.0)
    # 验证点：可按 source 和 error_type 两个维度分别筛选
```

## 模式 5: 手动验证指南

自动化测试能确认"代码执行了"，但监控测试的终极验证是"数据到达了外部平台"。手动验证指南在测试输出中打印具体步骤，告诉执行者如何确认。

```python
# conftest.py — 验证指南打印器

def print_apmplus_verification_guide(
    test_name: str,
    service_name: str,
    test_run_id: str,
    expected_traces: list[str] | None = None,
    expected_metrics: list[str] | None = None,
    expected_logs: list[str] | None = None,
):
    """测试输出中打印手动验证步骤。"""
    print(f"\n{'=' * 70}")
    print(f"APMplus Verification Guide: {test_name}")
    print(f"{'=' * 70}")
    print(f"Service Name: {service_name}")
    print(f"Test Run ID: {test_run_id}")
    print(f"{'-' * 70}")

    if expected_traces:
        print("\nExpected Traces (Span Names):")
        for trace in expected_traces:
            print(f"  - {trace}")
    if expected_metrics:
        print("\nExpected Metrics:")
        for metric in expected_metrics:
            print(f"  - {metric}")
    if expected_logs:
        print("\nExpected Logs:")
        for log in expected_logs:
            print(f"  - {log}")

    print(f"{'-' * 70}")
    print("Verification Steps:")
    print("1. Open APMplus console")
    print(f"2. Filter by service.name = '{service_name}'")
    print(f"3. Filter by deployment.environment = 'test'")
    print("4. Check the corresponding section (Trace/Metrics/Logs)")
    print(f"{'=' * 70}\n")
```

每个测试结束时调用：

```python
def test_counter_metric(self, monitoring_session, flush_delay, test_service_name, test_run_id):
    # ... 测试逻辑 ...
    flush_delay(3.0)

    print_apmplus_verification_guide(
        test_name="test_counter_metric",
        service_name=test_service_name,
        test_run_id=test_run_id,
        expected_metrics=[
            "test.counter.basic (count=5)",
            "test.counter.batch (count=10)",
        ],
    )
```

运行 `pytest -s` 时，输出类似：

```text
======================================================================
APMplus Verification Guide: test_counter_metric
======================================================================
Service Name: myservice-test-a1b2c3d4
Test Run ID: a1b2c3d4
----------------------------------------------------------------------
Expected Metrics:
  - test.counter.basic (count=5)
  - test.counter.batch (count=10)
----------------------------------------------------------------------
Verification Steps:
1. Open APMplus console
2. Filter by service.name = 'myservice-test-a1b2c3d4'
3. Filter by deployment.environment = 'test'
4. Check the corresponding section (Trace/Metrics/Logs)
======================================================================
```

## 适用场景

任何接入了 APM / Metrics / Tracing 的服务——无论是用 OpenTelemetry、Datadog Agent 还是云厂商 SDK。只要监控数据的目的地是外部平台，就需要这套模式。

## 要点

1. **监控测试的核心是"数据是否到达了外部平台"**，不是"代码是否执行了"。`assert True` 看起来像废话，但它的价值在于触发数据发送 + 配合手动验证指南
2. **flush 延迟是必须的**——批量导出是 OpenTelemetry 的设计特性，不是 bug。不等 flush 就断言等于没测
3. **手动验证指南是对自动化测试的补充，不是替代**——它把"去平台上看看"变成了可重复、有指引的操作
4. **TEST_RUN_ID 隔离**——每次测试生成唯一 ID，在外部平台上按 ID 过滤，不会被其他测试或生产数据干扰
5. **Fixture 生命周期管理**——监控系统有全局状态，不重置就会互相污染

> 参见 [audit-checklist.md](../audit-checklist.md) P2 成熟度提升。
