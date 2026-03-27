# Service Build Tips

> 按优先级排列：先满足上线门槛，再补工程基线，最后按需提升成熟度。
> 技术栈特定建议见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)。
> 代码示例以 Python 为主，但模式适用于任何语言。

---

## 1. 上线前必须满足的底线

以下是服务上线前的**硬性要求**，不满足任何一项都不该部署到生产：

- [ ] 秘钥不在代码中（通过环境变量 / Secret 注入）
- [ ] 所有端点有认证，用户只能访问自己的资源
- [ ] 输入校验到位（请求体、文件大小、参数类型）
- [ ] 有全局错误处理器，生产环境不泄露堆栈
- [ ] 数据库有备份，备份恢复演练过
- [ ] 有健康检查端点
- [ ] 可复现的容器构建（Dockerfile + 版本标签）
- [ ] 至少一个非生产环境
- [ ] 一条命令启动本地开发环境

> 参见 [examples/config-management.md](examples/config-management.md)、[examples/resource-isolation.md](examples/resource-isolation.md)。

## 2. 服务结构

一个 deployable unit 对应一个 repo。从模块化单体开始，除非有明确的扩容或团队边界才拆微服务。

推荐的分层原则（具体目录名按语言/框架习惯调整）：

```text
项目根/
├── app/（或 src/、internal/）
│   ├── api/                    # transport 层：路由、请求解析、响应格式化
│   ├── domain/                 # 核心业务逻辑（不依赖框架、不做 I/O）
│   ├── services/               # 编排层：组合 domain 逻辑 + 外部调用
│   ├── repositories/           # 数据访问层（DB 查询集中在这里）
│   ├── models/                 # 数据模型（ORM 或 schema 定义）
│   ├── config/                 # 配置管理
│   └── utils/                  # 工具函数
├── migrations/                 # 数据库 migration
├── scripts/                    # CLI 工具、运维脚本（与生产运行时隔离）
└── tests/
    ├── unit/
    └── integration/
```

关键原则：

- `api/` 层只做参数解析和响应格式化，不含业务逻辑
- `domain/` 是可以独立测试的纯业务逻辑，不依赖框架
- `services/` 编排业务流程，组合 domain + repository + 外部调用
- `scripts/` 与生产运行时隔离

> 参见 [examples/module-reorganization.md](examples/module-reorganization.md)。

## 3. 安全基础

### 输入校验

所有外部输入都不可信——用户请求、webhook、文件上传：

```python
# 请求体校验（框架通常自带）
class CreateTaskRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)
    max_results: int = Field(ge=1, le=100, default=10)

# 文件上传限制
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_EXTENSIONS = {".fasta", ".pdb", ".csv"}
```

### 错误处理

```python
# 全局异常处理器 — 不泄露内部细节
@app.exception_handler(Exception)
async def global_handler(request, exc):
    logger.error(f"Unhandled: {exc}", exc_info=True)  # 日志记录完整信息
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": "服务内部错误"},  # 返回脱敏信息
    )
```

### Rate Limiting

公网暴露的 API 必须有限流，防止滥用：

```python
# 简单方案：用中间件或反向代理（Nginx/Ingress）做限流
# 复杂方案：用 Redis 做滑动窗口
```

### 资源隔离

从第一天就做用户资源隔离，返回 404 而非 403（不暴露资源存在性）。

> 参见 [examples/resource-isolation.md](examples/resource-isolation.md)。

## 4. 配置管理

要点：

- 必填配置不给默认值 → 缺失时启动 fail fast
- 可选配置给**安全的**默认值（`DEBUG=False`，CORS 不是 `*`）
- 秘钥永远不硬编码，通过环境变量注入
- 不同环境差异通过配置文件管理，不在代码中写 if-else
- 提供 `.env.example` 模板，文档化所有配置项

> 参见 [examples/config-management.md](examples/config-management.md)。

## 5. 数据设计

### Migration 从第一天开始

无论什么语言，都用 migration 工具管理 schema 变更（Alembic / Flyway / Prisma / golang-migrate）。

- 每次变更有 up 和 down 脚本
- 生产环境 migration 作为显式步骤执行，不自动跑

### 连接池

数据库连接池是必须配置的，连接泄漏是小团队最常见的生产事故之一：

```python
# 关键参数
pool_size = 10          # 常驻连接数
max_overflow = 20       # 突发允许的额外连接
pool_pre_ping = True    # 每次使用前检查连接是否存活
pool_recycle = 3600     # 1小时回收，防止数据库端超时断开
```

### 存储架构

数据密集型服务考虑混合存储：

- **数据库**：元数据、索引、状态（小且高频查询）
- **文件系统/对象存储**：大文本、原始数据、中间结果
- **缓存**：热数据（按需引入，不是必须）

> 参见 [examples/storage-architecture.md](examples/storage-architecture.md)。

### 共享文件系统（多实例共享数据）

当多个 Pod 需要共享只读数据（模型文件、索引、数据库快照）或读写状态时，需选择合适的共享文件系统：

| 方案 | 适用场景 | K8s 挂载方式 |
|------|---------|-------------|
| **NAS** | 通用共享存储，延迟不敏感 | `storageClassName` 动态供给或静态 PV/PVC |
| **vePFS** | 高吞吐 / 低延迟场景（模型加载、大规模索引），火山引擎环境 | CSI 驱动静态 PV/PVC（`vepfs.csi.volcengine.com`） |

**vePFS CSI 配置要点：**

- 使用静态供给：手动创建 PV 绑定到 PVC，无 StorageClass
- PV volumeAttributes 需要：`fsid`、`mountServiceID`、`securityGroupID`、`subpath`
- CSI 认证 secret 放在 `kube-system` namespace
- accessModes 使用 `ReadWriteMany`
- reclaimPolicy 使用 `Retain`（保护数据）
- 通过 `subPath` 隔离不同服务 / 环境的数据目录

**选择建议：**

- 默认选 NAS（简单、通用、动态供给）
- 当模型文件 > 1GB、索引文件需要 memmap 访问、或多实例启动时间敏感时，优先选 vePFS

### 备份

- 数据库定期自动备份
- 备份恢复至少演练过一次
- 关键业务数据有跨区域副本（如果条件允许）

## 6. 外部依赖

**原则**：任何外部服务调用都应有抽象层，不直接散落在业务逻辑中。

好处：

- 换供应商只改实现层，不动业务逻辑
- 可以独立测试业务逻辑（用 fixture）和 I/O（用 mock）
- 支持 fallback（主服务不可用时回退到备选）

依赖安全：

- 锁定版本（lock file）
- 定期运行安全扫描（`pip audit` / `npm audit` / `go vuln`）
- 关注废弃库告警

> 参见 [examples/fetcher-abstraction.md](examples/fetcher-abstraction.md)。

## 7. 日志

- 用语言标准日志库，不自建框架
- 日志和 APM 监控解耦：日志是 debug 工具，APM 报告业务指标
- 格式统一：`[timestamp][LEVEL][module]: message`
- 带 request ID 贯穿调用链
- 级别可配置（开发 DEBUG，生产 INFO）

> 参见 [examples/logging-monitoring-separation.md](examples/logging-monitoring-separation.md)。

## 8. 运行时

### 启动

- 配置校验在启动时完成，缺失即报错退出
- 日志先于其他服务初始化
- 监控初始化失败不阻止服务启动

### 健康检查

- `/healthz`（或等价端点）：返回 200，证明进程活着
- `/readyz`：检查关键依赖（DB 连接），不检查下游服务

### 优雅关闭

- 注册 SIGTERM handler
- 停止接受新请求
- 等待进行中的请求完成（设超时上限）
- 清理后台任务（标记为 failed，让调用方可感知）
- 关闭连接池

> 参见 [examples/graceful-shutdown.md](examples/graceful-shutdown.md)。

### 超时

- HTTP 请求超时、DB 查询超时、下游 API 超时 **分别配置**
- 外部 API 调用必须有超时上限

## 9. API 文档

- 使用框架内置的 API 文档生成（OpenAPI / Swagger）
- 每个端点有描述、请求/响应示例
- 错误码有统一定义

## 10. 命名纪律

- 项目初期确定核心领域术语，所有层保持一致（model、API、缓存 key、前端 type、测试）
- 需要改名时，一次性改完所有层，不留一半旧名
- Feature flag 有生命周期：引入 → 全量验证 → 清理代码

> 参见 [examples/codebase-rename.md](examples/codebase-rename.md)。

---

## 条件触发建议

以下建议在特定场景下适用，不是所有服务都需要：

| 场景 | 参考文档 |
|------|---------|
| 多副本部署（replicas > 1） | [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md) §多副本安全 |
| 使用 Redis 做缓存/状态 | [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md) §Redis |
| 涉及实时推送（SSE/WebSocket） | [conditional-sse.md](conditional-sse.md) |
| 涉及分布式锁 / 任务队列 | [conditional-concurrency.md](conditional-concurrency.md) |
| 涉及多层存储（Redis + DB + FS） | [examples/three-layer-storage.md](examples/three-layer-storage.md) |
| AI/Science 服务 | 本文 §AI/Science |

## 11. AI/Science 服务额外建议

- 模型配置（model name、参数）集中管理，不散落各处
- LLM 调用走统一的 proxy/gateway，做 token 用量审计和成本控制
- 长时间计算用异步 + 轮询/推送模式（提交 → task_id → 查询状态）
- 中间结果按 task 隔离存储，支持断点续传
- 批处理有进度日志，不是跑完才知道结果
- 计算 session 持久化，服务重启后可恢复
