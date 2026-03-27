# 条件触发：CronJob / Scheduled Jobs

> 触发条件：服务包含定时批处理、日报任务、索引更新、清理任务或周期性同步任务。

## 审计时额外检查

- [ ] `concurrencyPolicy` 是否显式配置，避免重叠执行？
- [ ] 是否设置 `activeDeadlineSeconds`，防止任务挂死？
- [ ] 任务是否有历史保留策略，便于排障？
- [ ] 定时任务是否与常驻服务共享镜像和配置，避免环境漂移？
- [ ] 是否能看到最近成功时间、最近失败时间和执行时长？

## 建设建议

### 推荐配置

- `concurrencyPolicy: Forbid`
- `successfulJobsHistoryLimit: 3`
- `failedJobsHistoryLimit: 3`
- `backoffLimit: 1` 或更低
- `activeDeadlineSeconds`: 按业务最长执行时间设置

### 实施原则

- 任务入口使用 `--once` 或等价模式，执行完即退出
- 资源限制独立于常驻 Deployment
- 关键 CronJob 应有成功率、时长和 missed-run 监控
- 时区换算写进文档，不要只留 UTC cron 表达式

## 常见误区

- 复用主服务代码，但没有单独资源限制，导致任务高峰挤占在线流量
- 默认允许并发执行，慢任务与下一轮任务重叠
- 任务失败只有 Pod 日志，没有聚合指标或告警
