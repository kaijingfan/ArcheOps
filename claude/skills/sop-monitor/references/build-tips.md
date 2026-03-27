# Monitoring Build Tips

> 监控建设的目标不是“把数据都收集起来”，而是让团队在故障发生时更快知道、看清、止血。

---

## 1. 从用户可见故障倒推

先别从 CPU / 内存图开始，而是先回答：

1. 服务对用户承诺的结果是什么？
2. 用户最常遇到的失败是什么？
3. 值班的人最想第一时间知道什么？

通常最先落地的不是基础设施图，而是：

- API 成功率
- 关键接口延迟
- Worker 或任务成功率
- 队列积压或任务超时
- 外部依赖失败率

如果监控答不出“是不是影响用户、影响多大、从什么时候开始”，那它就还不够有用。

---

## 2. API 服务的最小观测基线

### Logs

- 统一结构化字段：`timestamp`、`level`、`service`、`env`、`version`、`request_id`、`trace_id`
- 错误日志至少带：
  - 失败接口或任务名
  - 错误类型
  - 关键上下文（但不泄露敏感内容）
  - 下游依赖名称

### Metrics

先上最少这组：

- `requests_total`
- `request_duration_seconds`
- `request_errors_total`
- `inflight_requests`
- `dependency_requests_total`
- `dependency_request_duration_seconds`

### Tracing

最先覆盖：

- HTTP / RPC 入口
- 数据库查询
- Redis / cache 调用
- 对第三方 API / 模型网关的请求

不要一开始就尝试把所有函数都做 span。先把边界打通，再精细化。

---

## 3. 告警设计顺序

推荐顺序：

1. 用户症状告警
2. 任务积压 / 阻塞告警
3. 依赖异常告警
4. 资源风险告警

### 先做的告警

- 错误率高
- 成功率低于基线
- P95 / P99 延迟异常
- Worker backlog 持续增长
- 下游依赖失败率显著上升

### 后做的告警

- 单机 CPU 高
- 单机内存高
- 单机磁盘高

这些资源类告警并不是没用，而是应该在它们与用户影响建立关系后再引入。

---

## 4. Dashboard 建设顺序

### Dashboard 1：Service Overview

必须能在一页看到：

- 请求量
- 成功率 / 错误率
- P95 / P99 延迟
- 当前版本 / 最近部署
- 实例健康

### Dashboard 2：Dependencies

至少包含：

- 数据库延迟 / 错误
- 缓存命中率 / 超时
- 第三方 API / 模型网关成功率和延迟

### Dashboard 3：Jobs / Pipelines

当服务存在 async 路径时，新增：

- 队列 backlog
- 等待时长
- 任务成功率
- 重试次数
- 死信队列 / 失败队列

---

## 5. SLO 起步方式

如果团队还没有正式 SLO，不要因为流程复杂就完全不做。可以先从 starter version 开始：

- API：`30 天成功率 >= 99.5%`
- 关键接口：`P95 < 800ms`
- 异步任务：`95% 在 10 分钟内完成`
- 关键模型调用：`成功率 >= 99%`

要求不必一开始就完美，但必须能解释为什么这些值反映用户体验。

---

## 6. 指标与日志的命名纪律

### 指标命名

- 使用稳定、可复用的前缀：例如 `api_`、`worker_`、`dependency_`
- 单位写清楚：`_seconds`、`_bytes`、`_total`
- 不把路径原文、user_id、论文 ID、prompt 内容直接作为 label

### 日志命名

- 事件类日志用稳定事件名，如 `paper.fetch.failed`
- 错误信息要能聚合，不要每次拼接过多动态内容
- 把“是什么失败了”和“为什么失败”拆成机器可过滤字段

---

## 7. Runbook 最小模板

每一条关键告警都应对应一个最小 runbook：

1. 这条告警代表什么用户影响
2. 先看哪一个 Dashboard
3. 先排查哪几个依赖
4. 常见止血动作是什么
5. 升级给谁

没有 runbook 的告警，通常只会把值班人叫醒，但不会缩短恢复时间。

---

## 8. 落地顺序建议

按这个顺序最稳：

1. 统一结构化日志字段
2. 打通 API RED 指标
3. 给关键下游调用加 tracing
4. 做 service overview dashboard
5. 加 2 到 4 条用户症状告警
6. 给 async / AI 路径补条件模块中的专项监控
7. 补 runbook 和版本标记

这样可以避免“一次性做太多，但没有一条真正可用”。

---

## 9. 条件触发补充

服务包含以下形态时，请继续加载专项建议：

- 队列 / Worker / CronJob / Batch → [conditional-async-jobs.md](conditional-async-jobs.md)
- 模型服务 / 科学计算 / GPU pipeline → [conditional-ai-science.md](conditional-ai-science.md)

实战参考：

- [examples/symptom-first-alerting.md](examples/symptom-first-alerting.md)
- [examples/queue-backlog-runbook.md](examples/queue-backlog-runbook.md)
- [examples/gpu-pipeline-observability.md](examples/gpu-pipeline-observability.md)
