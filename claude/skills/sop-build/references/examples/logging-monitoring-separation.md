# 示例：日志与监控解耦

## 问题

团队把日志和 APM 监控耦合在一个自建框架中：

```python
# 重构前：自建的 LoggerManager 同时管日志和 APM
class LoggerManager:
    """既管本地日志，又管 APM 上报"""

    def __init__(self):
        self.otel_enabled = app_settings.OTEL_ENABLED
        self.sub_switches = {
            "trace": True,
            "metrics": True,
            "logging": True,  # 本地日志竟然也受 OTEL 开关控制
        }

    def get_logger(self, name):
        # 如果 OTEL 关闭，连本地日志都不输出！
        if not self.otel_enabled:
            return NullLogger()
        return TracedLogger(name)  # 每条日志都带 trace span
```

问题：

- 关掉 APM（`OTEL_ENABLED=false`）→ 本地日志也没了
- 开发环境不需要 APM 但需要日志 → 被迫开启 APM
- 每条日志都创建 trace span → 性能开销大
- 自建框架难以维护，新人看不懂

## 重构方案

### 核心原则

```text
日志（Logging）= 开发调试工具，永远可用
监控（APM）= 生产观测工具，可选开启
两者独立初始化，独立开关
```

### 步骤 1：恢复标准 Python 日志

```python
# config/logging.py — 回归标准库
import logging

def setup_logging(log_name: str = "backend"):
    """
    标准 Python logging 配置。
    与 APM 无关，永远可用。
    """
    app_logger = logging.getLogger("app")

    # 统一格式
    formatter = logging.Formatter(
        "[%(asctime)s.%(msecs)03d][%(levelname)s][%(filename)s:%(lineno)d]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台输出
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    app_logger.addHandler(console_handler)

    # 文件输出（多 Pod 安全）
    pod_name = os.environ.get("POD_NAME", "local")
    log_dir = Path(f"/app/logs/{pod_name}")
    log_dir.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        log_dir / f"{log_name}.log",
        maxBytes=50_000_000,
        backupCount=5,
    )
    file_handler.setFormatter(formatter)
    app_logger.addHandler(file_handler)

    # 环境决定级别
    if app_settings.is_local_dev_environment():
        app_logger.setLevel(logging.DEBUG)
    else:
        app_logger.setLevel(logging.INFO)

    app_logger.propagate = False
```

### 步骤 2：独立的 APM Reporter

```python
# core/monitoring/reporter.py — APM 报告器
class APMReporter:
    """
    APM 事件报告器。
    只报告关键业务事件，不是每条日志都上报。
    """

    def __init__(self, tracer, meter):
        self.tracer = tracer
        self.meter = meter

    def report_search_completed(self, task_id: str, source: str, count: int):
        """报告搜索完成事件"""
        with self.tracer.start_as_current_span("search.completed") as span:
            span.set_attribute("task_id", task_id)
            span.set_attribute("source", source)
            span.set_attribute("result_count", count)

    def report_llm_call(self, model: str, tokens: int, latency_ms: float):
        """报告 LLM 调用指标"""
        self.meter.create_counter("llm.calls").add(1, {"model": model})
        self.meter.create_histogram("llm.latency").record(latency_ms)
        self.meter.create_counter("llm.tokens").add(tokens, {"model": model})
```

### 步骤 3：独立初始化

```python
# main.py — 日志和监控分别初始化
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. 日志永远先初始化（不依赖任何外部服务）
    setup_logging(log_name="backend-api")
    logger.info("日志系统已初始化")

    # 2. APM 可选初始化（失败不影响服务启动）
    try:
        monitor.initialize(MonitoringConfig.from_app_settings(app_settings))
        if app_settings.OTEL_ENABLED:
            logger.info("APM 监控已启用")
        else:
            logger.info("APM 监控已关闭")
    except Exception as exc:
        logger.warning(f"APM 初始化失败: {exc}，继续运行")

    yield
```

### 步骤 4：使用方式

```python
# 业务代码中
import logging
from app.core.monitoring import monitor

logger = logging.getLogger(__name__)  # 标准日志，永远可用

async def search_arxiv(query):
    logger.debug(f"开始搜索: {query}")  # 开发调试用

    results = await fetch_papers(query)
    logger.info(f"搜索完成: {len(results)} 条结果")  # 运行日志

    # APM 报告（只在启用时有效，否则是 no-op）
    reporter = monitor.get_reporter()
    if reporter:
        reporter.report_search_completed(
            task_id=current_task_id,
            source="arxiv",
            count=len(results),
        )

    return results
```

## 多 Pod 日志隔离

```yaml
# K8s Deployment — 注入 POD_NAME 环境变量
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

```text
# 日志目录结构（NAS 共享存储上）
/app/logs/
├── backend-api-pod-abc/
│   └── backend-api.log
├── backend-api-pod-def/
│   └── backend-api.log
└── scheduler-cronjob-xyz/
    └── scheduler.log
```

## 效果

- 关闭 APM 不影响日志输出
- 开发环境无需配置 APM 就能看到完整日志
- APM 只报告关键业务事件，性能开销可控
- 日志用标准库，新人无学习成本
- 多 Pod 日志不再冲突

## 关键原则

1. **日志是基础设施**，永远可用，永远先初始化
2. **APM 是可选增强**，失败不影响服务运行
3. **日志记录一切**（debug 用），APM 只报告关键指标
4. **用标准库**，不自建框架 — `logging.getLogger(__name__)` 就够了
