# 实战：从 CPU 告警转向用户症状优先的监控

## 场景

一个论文检索与总结服务已经接入了基础监控，但值班体验很差：

- 面板里只有 CPU、内存、Pod 重启次数
- 夜里经常收到 CPU 高告警，但用户其实没有明显影响
- 真正影响用户时，往往是第三方检索 API 超时或 Worker backlog 积压
- 事故发生后，需要同时翻日志、K8s 面板和第三方后台，定位很慢

团队的问题不是“完全没有监控”，而是监控没有围绕用户故障组织。

## 重构目标

把观测重点从“资源是否忙”转成“用户是否受影响、故障发生在哪一层、值班人第一步看什么”。

## 重构前

### 原始告警

```text
alert: pod_cpu_high
expr: container_cpu_usage_seconds_total > 0.8
for: 5m
```

```text
alert: memory_high
expr: container_memory_working_set_bytes / container_spec_memory_limit_bytes > 0.9
for: 5m
```

问题：

- CPU 高不一定影响用户
- 单实例瞬时波动经常误报
- 无法判断是 API 慢、下游超时还是队列积压

## 重构方案

### 1. 定义用户症状指标

先补最关键的三类指标：

```text
api_requests_total{route, status_class}
api_request_duration_seconds{route}
worker_queue_depth{queue}
```

如果服务依赖第三方检索或模型网关，再补：

```text
dependency_requests_total{dependency, status_class}
dependency_request_duration_seconds{dependency}
```

### 2. 新的告警顺序

#### 告警 A：关键接口错误率升高

```text
alert: api_error_rate_high
expr: (
  sum(rate(api_requests_total{route="/search",status_class="5xx"}[5m]))
  /
  sum(rate(api_requests_total{route="/search"}[5m]))
) > 0.05
for: 10m
```

#### 告警 B：关键接口延迟异常

```text
alert: api_latency_p95_high
expr: histogram_quantile(
  0.95,
  sum by (le) (rate(api_request_duration_seconds_bucket{route="/search"}[5m]))
) > 1.5
for: 10m
```

#### 告警 C：Worker backlog 持续增长

```text
alert: worker_backlog_growing
expr: max_over_time(worker_queue_depth{queue="summarize"}[10m]) > 100
for: 10m
```

这些告警更接近真实用户影响，也更能指向问题位置。

### 3. Dashboard 重组

把监控分成三层：

1. Service Overview
   - 请求量
   - 成功率
   - P95 延迟
   - 当前版本
2. Dependencies
   - 检索 API 成功率 / 延迟
   - 模型网关成功率 / 延迟
3. Jobs
   - summarize queue backlog
   - worker success rate
   - oldest job age

### 4. 最小 runbook

给每个告警补一个“先看什么”：

```text
api_error_rate_high:
1. 打开 Service Overview，看是否所有路由都受影响
2. 切到 Dependencies，看第三方检索 API 是否错误率升高
3. 如果只在新版本出现，优先回滚最近部署
```

```text
worker_backlog_growing:
1. 看 queue depth 和 oldest job age 是否同时上升
2. 看 worker success rate 是否下降
3. 看模型网关或数据库延迟是否异常
4. 必要时临时扩 worker 副本或暂停低优先级任务
```

## 效果

- 夜间噪音告警显著减少
- 真正有用户影响的故障更早被发现
- 值班人第一步知道该看哪里，不再全靠经验
- 故障能快速判断是 API 层、依赖层还是 Worker 层

## 关键原则

1. 资源告警不是不要，而是不能放在最前面
2. 一页 overview 必须先回答“用户有没有受影响”
3. 每条关键告警都要有 first-check runbook
4. 依赖型服务必须同时看自身与下游，不然定位永远慢一拍
