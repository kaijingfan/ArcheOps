# 条件触发：AI / Science / GPU Pipelines

> 触发条件：服务包含 LLM 调用、模型推理、科学计算、GPU 作业、实验流水线或大规模数据处理。

## 审计时额外检查

### 用户体验与业务结果

- [ ] 是否能看到模型请求成功率、超时率和端到端延迟？
- [ ] 是否能看到关键任务的完成率，而不是只看到 GPU 利用率？
- [ ] 是否能区分用户输入异常、模型网关异常、资源不足、代码缺陷和输出质量问题？

### 成本与容量

- [ ] token 用量、第三方 API 成本或 GPU 时间是否被量化？
- [ ] 显存占用、GPU 等待时间、批处理时长是否可见？
- [ ] 模型缓存命中率、复用率、重试率是否可见？

### 数据与质量

- [ ] 数据集版本、索引版本、prompt 版本、模型版本是否可关联到结果和告警？
- [ ] 是否有质量回归信号，例如通过率、人工验收失败率、离线评估得分？
- [ ] 是否能看到“输出为空”“结构错误”“工具调用失败”等 AI 特有失败分类？

## 建设建议

### 最少应有的指标

- `model_requests_total`
- `model_request_duration_seconds`
- `model_request_errors_total`
- `model_tokens_total`
- `gpu_memory_bytes`
- `gpu_utilization_ratio`
- `pipeline_stage_duration_seconds`
- `pipeline_stage_failures_total`

### 标签建议

可用标签：

- `model`
- `provider`
- `stage`
- `env`
- `version`

避免直接作为 label 的内容：

- prompt 原文
- paper_id / sample_id / experiment_id 原值
- user_id
- traceback 全文

### 告警建议

- 模型调用成功率下降
- 关键 stage P95 持续升高
- GPU 资源耗尽导致排队
- 输出结构化失败率异常
- 成本在短时窗口内突增

## 常见误区

- 只有 GPU 利用率图，没有任务成功率
- 只监控模型调用时长，不监控整个 pipeline 完成时长
- 把 prompt、论文标题、实验编号直接打成 labels
- 无法将问题关联到模型版本 / prompt 版本 / 数据集版本
