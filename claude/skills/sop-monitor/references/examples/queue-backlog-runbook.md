# 实战：把“看到 backlog 高”补成真正可执行的排障 runbook

## 场景

一个带后台 worker 的服务已经有队列监控：

- `queue_depth`
- `job_failed_total`
- `job_execution_duration_seconds`

但值班时仍然很痛苦，因为大家只知道“队列高了”，不知道第一步该看哪里。

## 问题

常见症状：

- backlog 高，但不知道是流量猛增还是 worker 挂了
- worker 失败率高，但不知道是数据库、模型网关还是业务逻辑问题
- 告警只会把人叫醒，不会缩短恢复时间

## 目标

把“指标存在”推进到“值班人接到告警后能立刻行动”：

1. 告警表达更聚焦
2. Dashboard 分层更清晰
3. 每条关键告警配最小 runbook

## 重构前

```text
alert: queue_depth_high
expr: queue_depth > 100
for: 5m
```

问题：

- 阈值简单粗暴
- 没有结合 oldest job age
- 不知道 queue 是在恢复还是在恶化

## 重构方案

### 1. 补全关键指标

```text
queue_depth{queue}
job_oldest_age_seconds{queue}
job_completed_total{queue,status}
job_execution_duration_seconds{queue}
job_retried_total{queue}
```

### 2. 告警从“单点高”改成“持续恶化”

```text
alert: queue_backlog_growing
expr: max_over_time(queue_depth{queue="summarize"}[10m]) > 100
for: 10m
```

```text
alert: oldest_job_stuck
expr: max_over_time(job_oldest_age_seconds{queue="summarize"}[10m]) > 900
for: 10m
```

```text
alert: worker_failures_high
expr: increase(job_failed_total{queue="summarize"}[10m]) > 20
for: 10m
```

### 3. Dashboard 收敛成三层

1. Queue health
   - queue depth
   - oldest job age
   - completed / failed / retried
2. Worker health
   - execution duration
   - worker replicas
   - CPU / memory
3. Dependencies
   - DB latency
   - model gateway latency
   - cache / queue broker errors

### 4. 最小 runbook

```text
queue_backlog_growing
1. 看 queue depth 和 oldest job age 是否同步上升
2. 看 worker_failures_high 是否同时触发
3. 切到 Dependencies，看 DB / model gateway 是否异常
4. 如果 backlog 仍增长，临时扩 worker 或暂停低优先级任务
```

```text
oldest_job_stuck
1. 先看 stuck 的 queue 是否只有单一 job type
2. 看 job_execution_duration_seconds 是否异常升高
3. 检查是否有下游依赖 timeout
4. 必要时人工清理卡死任务并保留样本数据用于复盘
```

## 效果

- backlog 告警不再只是“知道坏了”，而是能更快判断坏在哪
- 值班人第一步有明确动作
- 队列、worker、依赖三个层次不再混在一起

## 关键原则

1. backlog 要和 oldest job age 一起看
2. 队列告警必须配 runbook
3. 先判断调度问题、执行问题还是依赖问题
