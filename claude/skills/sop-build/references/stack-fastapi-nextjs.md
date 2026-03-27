# 技术栈特定检查：FastAPI + Next.js + K8s + Redis

> 当服务使用 Python FastAPI 后端 + Next.js 前端 + Kubernetes 部署 + Redis 缓存时，以下检查项适用。
> 这些是通用 [audit-checklist.md](audit-checklist.md) 的补充，不是替代。

---

## FastAPI 后端

### 配置管理

- [ ] 是否使用 Pydantic Settings（`BaseSettings`）做类型安全配置？
- [ ] 必填字段是否没有默认值（缺失时启动即报错）？
- [ ] 是否支持 `.env.local` 覆盖？（本地开发不修改代码）

```python
class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local")
    DATABASE_URL: str           # 必填，无默认值
    REDIS_HOST: str = "localhost"  # 可选，安全默认值
    OTEL_ENABLED: bool = False
```

### 数据库

- [ ] 使用 Alembic 管理 migration？
- [ ] SQLAlchemy 连接池参数是否配置？（`pool_size`、`max_overflow`、`pool_pre_ping`）
- [ ] 异步端点中是否正确管理 DB session 生命周期？（避免 session 泄漏）
- [ ] SSE 等长连接中是否及时释放 DB session？（不占着连接不放）

### 依赖注入

- [ ] 使用 `Depends()` 做认证和所有权校验注入？
- [ ] 校验逻辑是否集中在 `deps.py` 而非散落各端点？

```python
# api/v1/deps.py — 集中校验
async def verify_task_ownership(
    task_id: str,
    user: User = Depends(get_current_user),
) -> Task:
    task = await repo.get(task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(404)
    return task
```

### 异步安全

- [ ] CPU 密集操作是否放到 `run_in_executor`？（避免阻塞事件循环）
- [ ] 同步 DB 调用是否包装为异步？

---

## Kubernetes 部署

### Pod 配置

- [ ] `resources.requests` 和 `resources.limits` 是否定义？
- [ ] `terminationGracePeriodSeconds` 是否给足关闭时间？（默认 30s）
- [ ] CronJob 是否配置了时区？（`timeZone` 或 Volcano 注解）
- [ ] 是否注入 `POD_NAME` 环境变量？（用于日志隔离等）

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

### 多副本安全

- [ ] 进程内缓存（`TTLCache`、全局 dict）是否已迁移到 Redis？
- [ ] 定时任务是否用独立 CronJob 而非在每个 Pod 内跑？
- [ ] 全局定时任务（watchdog）是否有 leader election？
- [ ] 文件上传是否持久化到对象存储（S3/TOS），而非 Pod 本地磁盘？
- [ ] 多 Pod 共享 NAS 时，日志是否按 `POD_NAME` 隔离目录？

> 参见 [examples/multi-replica-cache.md](examples/multi-replica-cache.md)。

### 启动环境校验

- [ ] 生产环境是否禁止使用 memory store / SQLite / localhost Redis？

```python
def validate_production_config(settings):
    if not settings.is_local_dev_environment():
        if settings.USE_MEMORY_STORE:
            raise RuntimeError("Memory store not allowed in production")
        if "sqlite" in settings.DATABASE_URL:
            raise RuntimeError("SQLite not allowed in production")
```

### Migration

- [ ] Alembic migration 是否作为 init container 或手动 Job 执行？
- [ ] 不是每个副本启动时自动跑 migration？

### 镜像与部署

- [ ] 镜像 tag 包含时间戳 + commit hash？（如 `20260317.1430-abc1234`）
- [ ] 有构建元数据 label？（构建时间、分支、commit）
- [ ] 部署脚本是否标准化？（不是每个环境一套不同的脚本）

---

## Redis

### Key 管理

- [ ] 使用单 DB + key prefix 模式？（Redis Cluster 不支持多 DB）
- [ ] Key prefix 用 enum 管理，而非手写字符串？
- [ ] Key 命名遵循 `{app}:{domain}:{resource}:{id}` 格式？

```python
class RedisKeyPrefix(str, Enum):
    VERIFICATION_CODE = "myapp:verification:code"
    SESSION_USER = "myapp:session:user"
    TASK_STATUS = "myapp:task:status"
    RATE_LIMIT = "myapp:ratelimit"
```

> 参见 [examples/redis-key-prefix.md](examples/redis-key-prefix.md)。

### 缓存策略

- [ ] 缓存是否设置了合理的 TTL？（不是永久缓存）
- [ ] 缓存失效时是否有 DB fallback + 回填？
- [ ] Redis 不可用时服务是否仍然可用？（graceful degradation）

### 连接

- [ ] Redis 连接是否使用连接池？
- [ ] 生产环境 Redis 是否配置了密码认证？
- [ ] 环境隔离是否通过不同 DB index 或不同实例？

---

## Next.js 前端

### 构建与部署

- [ ] 是否使用 `next/font` 替代 CSS `@import` 加载字体？（性能）
- [ ] `optimizePackageImports` 是否启用？
- [ ] 构建产物是否有内容哈希？（缓存友好）

### 状态管理

- [ ] 持久化状态（Zustand persist 等）是否处理了 rehydration 竞态？
- [ ] 跨 tab 同步是否考虑了数据一致性？

### 安全

- [ ] API 调用是否走 Next.js API routes 代理？（不暴露后端地址）
- [ ] JWT token 刷新逻辑是否正确？（401 时自动刷新后重试）

### 可访问性

- [ ] 按钮和交互元素的触摸目标是否足够大？（>= 44px）
- [ ] 是否有 ARIA 标签和键盘导航支持？
- [ ] 颜色对比度是否符合 WCAG 标准？
