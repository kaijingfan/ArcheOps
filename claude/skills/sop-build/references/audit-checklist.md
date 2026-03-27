# Service Audit Checklist

> 本清单按优先级分层：P0 是上线门槛，P1 是工程基线，P2 是成熟度提升。
> 技术栈特定检查（FastAPI、K8s、Redis 等）见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)。
> 条件触发检查（SSE、分布式锁等）见对应的 conditional-*.md。

---

## P0 — 上线门槛

> 不满足任何一项就不该上生产。

### 安全基础

- [ ] 秘钥是否外置（环境变量 / Secret），而非硬编码在代码中？
- [ ] 是否存在硬编码的 API Key、密码、IP 地址？
- [ ] 所有 API 端点是否都要求认证？是否有遗漏的端点？
- [ ] 用户只能访问自己的资源（资源隔离/所有权校验）？
- [ ] 输入校验是否到位？（请求体校验、文件上传大小限制、参数类型检查）
- [ ] 错误响应是否脱敏？（不暴露内部堆栈、SQL 语句、供应商信息）
- [ ] CORS 是否限制为允许的域名？（生产环境不是 `*`）

> 参见 [examples/config-management.md](examples/config-management.md)、[examples/resource-isolation.md](examples/resource-isolation.md)。

### 数据安全

- [ ] 数据库有备份策略？备份恢复是否演练过？
- [ ] Schema 变更是否通过 migration 管理，而非手动 SQL？
- [ ] 敏感数据（密码、token）是否加密存储？

### 基础可用性

- [ ] 有健康检查端点（liveness），且开销低？
- [ ] 有 readiness 端点，验证关键依赖（DB 连接等）？
- [ ] 容器镜像有版本标签，而非只用 `latest`？
- [ ] 有至少一个非生产环境（staging / test）？
- [ ] 一条命令能启动本地开发环境？
- [ ] 可复现的容器构建（Dockerfile 存在且可用）？

### 基础错误处理

- [ ] 有全局异常处理器？（未捕获异常返回 500，不泄露细节）
- [ ] 4xx 和 5xx 错误有清晰的分类？（客户端错误 vs 服务端错误）
- [ ] 错误返回格式稳定、机器可读？（统一的 error schema）

---

## P1 — 工程基线

> 上线后应尽快补齐，避免运维债务累积。

### 代码组织

- [ ] 是否有清晰的服务入口点（`main.py` / `app.go` / `index.ts`）？
- [ ] transport（API 路由）、domain（业务逻辑）、persistence（数据访问）是否分层？
- [ ] 一次性脚本、CLI 工具是否隔离在 `scripts/`？
- [ ] 生成代码、notebook 输出、实验代码是否排除在运行时模块外？

> 参见 [examples/module-reorganization.md](examples/module-reorganization.md)。

### 配置管理

- [ ] 环境变量是否在启动时校验，缺失则 fail fast？
- [ ] 开发环境默认值在 prod 是否安全？（`DEBUG=True`、`CORS=*` 是否残留）
- [ ] 不同环境（dev/test/prod）的配置差异是否显式声明？
- [ ] 是否使用类型安全的配置管理方案？

> 参见 [examples/config-management.md](examples/config-management.md)。

### API 设计

- [ ] 写入接口在可能重试的场景下是否幂等？
- [ ] 下游调用是否定义了 timeout 和降级策略？
- [ ] 长时间运行的任务是否移到异步执行？
- [ ] API 是否有版本控制（如 `/v1/` 前缀）？
- [ ] 是否有 API 文档（OpenAPI/Swagger 自动生成）？
- [ ] 公网暴露的 API 是否有 rate limiting？

### 数据库

- [ ] 外键、唯一约束、索引是否与实际查询模式匹配？
- [ ] 事务范围是否合理？
- [ ] 是否有明显的 N+1 查询或无界全表扫描？
- [ ] 数据库连接池是否正确配置？（连接泄漏是常见生产事故）
- [ ] 大文本字段是否考虑外置存储？
- [ ] 数据生命周期管理（TTL、归档、清理）是否有策略？

> 参见 [examples/storage-architecture.md](examples/storage-architecture.md)。

### 日志

- [ ] 日志是否结构化（统一格式），包含 timestamp、level、module？
- [ ] 是否有 request ID 贯穿日志和调用链？
- [ ] 日志级别是否可配置（dev=DEBUG, prod=INFO）？
- [ ] 日志系统是否独立于 APM 监控？（关掉 APM 不影响日志）

> 参见 [examples/logging-monitoring-separation.md](examples/logging-monitoring-separation.md)。

### 外部依赖

- [ ] 依赖版本是否锁定（lock file 存在）？
- [ ] 是否有已知安全漏洞？（`pip audit` / `npm audit` / `go vuln`）
- [ ] 外部服务（API、第三方平台）是否有抽象层？
- [ ] 外部服务不可用时是否有 fallback 或 graceful degradation？

> 参见 [examples/fetcher-abstraction.md](examples/fetcher-abstraction.md)。

### 运维

- [ ] 优雅关闭：SIGTERM 时排空请求、清理进行中的任务？
- [ ] 有部署元数据（构建时间、commit hash）？
- [ ] 有基本的告警和通知渠道？
- [ ] Resource limits 已定义（内存、CPU）？

> 参见 [examples/graceful-shutdown.md](examples/graceful-shutdown.md)。

### 命名与代码卫生

- [ ] 领域术语是否全局一致？（不存在同一概念用多个名字）
- [ ] 是否有死代码、被注释掉的代码、标记 deprecated 但未清理的代码？
- [ ] Feature flag 是否有生命周期管理？（引入 → 全量 → 清理）

> 参见 [examples/codebase-rename.md](examples/codebase-rename.md)。

---

## P2 — 成熟度提升

> 随服务规模和复杂度增长，按需引入。

### 多副本安全 *(当 replicas > 1)*

- [ ] 进程内缓存（SimpleCache、全局 dict）是否已迁移到分布式缓存？
- [ ] 文件上传是否持久化到共享存储，而非 Pod 本地磁盘？
- [ ] 定时任务是否每个副本都重复执行？
- [ ] 多副本是否会并发写同一个文件？
- [ ] 启动时是否校验存储配置安全？（生产禁用 memory store；SQLite 见 [conditional-sqlite.md](conditional-sqlite.md)）
- [ ] 共享文件系统类型是否匹配场景？（NAS 通用场景 / vePFS 高吞吐大模型场景）
- [ ] vePFS 挂载是否使用静态 PV/PVC + CSI 驱动？（非 StorageClass 动态供给）

> 参见 [examples/multi-replica-cache.md](examples/multi-replica-cache.md)。

### 服务接口抽象 *(当存储模式分支 > 5 处)*

- [ ] 存储模式切换是否通过接口抽象，而非 if/else 分支？
- [ ] 测试中是否能独立替换各层实现？

> 参见 [examples/protocol-based-di.md](examples/protocol-based-di.md)。

### 条件触发检查

以下检查在特定场景下适用：

- **涉及实时推送**（SSE/WebSocket）→ 见 [conditional-sse.md](conditional-sse.md)
- **涉及分布式锁 / 任务队列** → 见 [conditional-concurrency.md](conditional-concurrency.md)
- **使用 SQLite 作为线上存储** → 见 [conditional-sqlite.md](conditional-sqlite.md)
- **使用 FastAPI + Next.js + K8s + Redis** → 见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)

### AI/Science 服务 *(当服务涉及模型推理或科学计算)*

- [ ] 模型推理路径是否有 timeout 和 partial failure 处理？
- [ ] LLM/模型调用是否有 token 用量追踪和成本控制？
- [ ] 模型配置（model name、参数）是否集中管理？
- [ ] 大规模批处理是否有进度追踪和断点续传？
- [ ] 计算服务 session 是否有持久化和恢复机制？
