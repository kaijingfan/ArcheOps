# Monitoring Audit Checklist

> 本清单按优先级分层：P0 是生产观测底线，P1 是工程基线，P2 是成熟度提升。
> 如果服务包含队列 / Worker / CronJob，请继续检查 [conditional-async-jobs.md](conditional-async-jobs.md)。
> 如果服务包含模型推理、科学计算或 GPU pipeline，请继续检查 [conditional-ai-science.md](conditional-ai-science.md)。

---

## P0 — 生产观测底线

> 不满足这些项时，故障会慢发现、慢定位，或者根本解释不清影响面。

### Logging

- [ ] 日志是结构化 JSON 或等价格式，而不是只输出不可查询的纯文本？
- [ ] 每条请求级日志至少包含 `request_id` / `trace_id` / `service` / `version` / `env` / `severity`？
- [ ] 错误日志包含可以支撑定位的上下文，而不仅是 `"request failed"` 这类空洞描述？
- [ ] 敏感字段（token、cookie、Authorization、手机号、邮箱、prompt 原文、用户输入）已脱敏或截断？
- [ ] 服务启动、关闭、依赖初始化失败、配置缺失等关键 lifecycle 事件有明确日志？

### Metrics

- [ ] API 服务具备基础 RED 指标：`requests_total`、`request_duration_seconds`、`request_errors_total`？
- [ ] 有能看出资源耗尽趋势的指标：CPU、内存、线程池、连接池、队列积压、GPU 显存等？
- [ ] 指标 label 有边界，不会把 `user_id`、完整 URL、prompt 内容等高基数字段打进去？
- [ ] 指标可以按环境 / 版本 / 实例拆分，支持快速判断“是不是这次发布引入的”？

### Tracing

- [ ] 入口请求会启动 trace，跨 HTTP / DB / cache / queue 的关键下游调用可追踪？
- [ ] 慢请求或失败请求能从 trace 中看出时间都耗在哪一层？
- [ ] sampling 策略是显式配置的，而不是默认值或完全未知？
- [ ] trace 与日志可关联（至少能通过 trace_id / request_id 串起来）？

### Alerts

- [ ] 告警先覆盖用户可见故障，而不是只覆盖 CPU / 内存？
- [ ] 至少有一条“请求错误率高”或“成功率下降”的告警？
- [ ] 至少有一条“关键接口延迟异常”或“关键任务积压”的告警？
- [ ] 每条告警都标明 owner、严重级别、处置入口和 first-check 方向？
- [ ] 噪音告警有显式治理机制，而不是长期被静音？

### Dashboards & Incident Readiness

- [ ] 至少有一个服务概览面板，能同时看到流量、错误、延迟、饱和度和版本？
- [ ] 至少有一个依赖或下游面板，能判断问题是在本服务还是在数据库 / 缓存 / 第三方 API？
- [ ] 部署事件、版本变更、配置变更能在面板上看见？
- [ ] on-call 能在几分钟内回答“是不是坏了、从什么时候开始、影响谁、最近改了什么”？

---

## P1 — 工程基线

> 上线后应尽快补齐，避免监控长期停留在“看得到一点，但不够定位”。

### Dashboard Design

- [ ] Dashboard 不是杂乱堆图，而是按“概览 → 依赖 → 深挖”分层组织？
- [ ] 核心图表有统一时间范围、单位和标签命名，跨面板对比不混乱？
- [ ] Dashboard 能区分整体故障、单实例故障、单租户故障和单版本故障？

### SLO / Error Budget

- [ ] 至少一个面向用户价值的 SLO 已明确，例如成功率、P95 延迟、任务完成率？
- [ ] 告警阈值与 SLO 或明确业务假设绑定，而不是拍脑袋设定？
- [ ] 有错误预算的消费视角，知道近期是在“稳定”还是在“持续透支”？

### Ownership & Runbook

- [ ] 每类关键告警都有对应值班组或系统 owner？
- [ ] Runbook 至少包含：看哪个 Dashboard、先排查什么依赖、如何回滚或止血？
- [ ] 监控术语、指标口径、字段定义有文档，不依赖个别人脑内知识？

### Telemetry Quality

- [ ] 指标命名统一，避免同类指标使用多个前缀或单位不一致？
- [ ] Trace span 命名稳定，关键业务路径不会频繁改名导致历史不可比？
- [ ] 日志级别使用克制，error/warn/info/debug 的边界清晰？
- [ ] 高流量场景下，日志量、trace 采样和指标存储成本是可控的？

### Dependency Visibility

- [ ] 外部依赖有单独可视化：数据库、缓存、消息队列、对象存储、模型网关、第三方 API？
- [ ] 能区分“依赖本身慢”与“本服务调用依赖方式有问题”？
- [ ] 慢 SQL、超时 HTTP 调用、缓存 miss、队列堆积等典型问题有可观测证据？

---

## P2 — 成熟度提升

> 团队有余力时再推进，目标是减少灰度期风险和提升复杂系统的定位效率。

### Proactive Monitoring

- [ ] 关键业务路径有合成探测（synthetic checks）或定时 smoke 流程？
- [ ] 灰度发布期间有按版本分组的错误率 / 延迟观察窗口？
- [ ] 部署后有自动观测检查，而不是只看“Pod 起没起来”？

### Cost / Cardinality / Retention

- [ ] 高基数指标有显式限制和 review 机制？
- [ ] 日志与 trace 的 retention 策略与排障价值匹配，避免无意义堆成本？
- [ ] GPU / token / 第三方 API 成本被纳入监控面板，而不仅在账单系统里看？

### Complex Workflows

- [ ] 多阶段任务、DAG、Agent workflow 或科学流水线有阶段级指标和状态迁移观测？
- [ ] 失败被明确分类：用户输入问题、依赖异常、资源不足、代码错误、模型输出异常？
- [ ] 重试、补偿、降级、fallback 行为本身也被记录和量化？
