# 实战：为 AI / GPU 流水线补齐“结果、成本、容量”三类观测

## 场景

一个模型推理与批处理服务已经有基础 GPU 面板：

- GPU utilization
- GPU memory
- Pod restart count

但团队依然回答不了这些关键问题：

- 用户是不是在变慢
- 模型调用是不是在失败
- 成本是不是突然升高
- 问题出在模型网关、GPU 资源还是 pipeline 某个 stage

## 问题

只看 GPU 利用率，不足以支撑 AI 服务值班：

- GPU 忙不一定代表用户体验差
- 模型调用失败可能来自 provider，而不是本机资源
- pipeline 某个 stage 卡住时，GPU 图也不一定明显异常

## 目标

把观测从“机器忙不忙”升级成：

1. 关键结果是否达标
2. 成本是否可控
3. 容量瓶颈出现在哪一层

## 重构方案

### 1. 增加结果类指标

```text
model_requests_total{model,provider,status}
model_request_duration_seconds{model,provider}
pipeline_stage_duration_seconds{stage}
pipeline_stage_failures_total{stage,reason}
```

### 2. 增加成本与容量指标

```text
model_tokens_total{model,provider}
gpu_memory_bytes{device}
gpu_utilization_ratio{device}
job_wait_duration_seconds{queue}
```

### 3. 失败分类标准化

不要只记录“failed”，至少分成：

- `provider_timeout`
- `provider_5xx`
- `output_schema_invalid`
- `resource_exhausted`
- `business_validation_failed`

### 4. Dashboard 分层

1. User impact
   - model success rate
   - end-to-end latency
   - pipeline completion rate
2. Cost & capacity
   - token volume
   - GPU memory
   - GPU utilization
   - queue wait duration
3. Stage diagnostics
   - stage latency
   - stage failures by reason
   - provider latency / errors

### 5. 告警建议

```text
alert: model_success_rate_drop
expr: (
  sum(rate(model_requests_total{status="success"}[10m]))
  /
  sum(rate(model_requests_total[10m]))
) < 0.98
for: 10m
```

```text
alert: pipeline_stage_p95_high
expr: histogram_quantile(
  0.95,
  sum by (le) (rate(pipeline_stage_duration_seconds_bucket{stage="summarize"}[10m]))
) > 30
for: 10m
```

```text
alert: token_cost_spike
expr: increase(model_tokens_total[30m]) > BASELINE_X_2
for: 15m
```

## 效果

- 团队能区分“资源忙”和“用户真的受影响”
- 失败原因不再全部挤在一个桶里
- 成本异常也能进入观测面板，而不是等账单出来才发现

## 关键原则

1. AI 服务必须同时看结果、成本、容量
2. GPU 指标只是容量视角，不是完整观测
3. 失败分类必须标准化，不然没有可行动性
