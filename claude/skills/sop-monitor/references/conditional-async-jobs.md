# 条件触发：Async Jobs / Workers / CronJobs

> 触发条件：服务包含消息队列、后台 Worker、CronJob、批处理任务或长耗时流水线。

## 审计时额外检查

### 核心可见性

- [ ] 是否能看到 backlog / queue depth，而不是只看到“worker 进程还活着”？
- [ ] 是否能看到 job 从入队到完成的总时长，而不只是执行函数本身时长？
- [ ] 是否能看到成功、失败、重试、死信、取消的分布？
- [ ] 是否能按 queue / job type / worker pool 聚合，而不会产生高基数问题？

### 故障定位能力

- [ ] 是否能区分“任务执行慢”与“任务根本没被调度”？
- [ ] 是否能看到 stuck jobs、长时间运行任务和反复重试任务？
- [ ] 是否能判断 backlog 上升是因为流量突增、依赖异常还是 worker 容量不足？
- [ ] 定时任务是否记录最近成功时间、最近失败时间和下一次计划执行时间？

### 告警建议

- [ ] backlog 持续增长
- [ ] oldest job age 超过阈值
- [ ] success rate 下降
- [ ] retry / dead-letter rate 上升
- [ ] scheduler missed run 或 CronJob 连续失败

## 建设建议

### 最少应有的指标

- `queue_depth`
- `job_oldest_age_seconds`
- `job_wait_duration_seconds`
- `job_execution_duration_seconds`
- `job_completed_total`
- `job_failed_total`
- `job_retried_total`
- `job_dead_letter_total`

### Trace 边界

至少追踪这些阶段：

1. API / scheduler enqueue
2. queue receive
3. worker execute
4. downstream dependency calls
5. result persist / callback / emit

### Dashboard 布局

一页回答三个问题：

1. 积压是否在增长
2. 哪类 job 最慢 / 最容易失败
3. 是调度问题、执行问题还是依赖问题

## 常见误区

- 只监控 worker 容器 CPU，不监控 backlog
- 只监控任务执行时间，不监控等待时间
- 把每个 job_id 都打成 label，直接造成时序系统高基数爆炸
- 任务失败只打 error log，没有聚合指标
