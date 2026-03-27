# Deploy Audit Checklist

> 本清单按优先级分层：P0 是上线门槛，P1 是工程基线，P2 是成熟度提升。
> 条件触发检查见对应的 conditional-*.md（Ingress、共享存储、数据库迁移、定时任务）。

---

## P0 — 上线门槛

> 不满足任何一项就不该部署到生产。

### 容器构建

- [ ] Dockerfile 存在且 `docker build` 可复现？
- [ ] 使用多阶段构建，运行镜像不含构建工具链（gcc、node_modules/devDependencies 等）？
- [ ] 容器以非 root 用户运行（`USER 1001` 或等效）？特权容器需有明确理由（如 bwrap 沙箱）。
- [ ] 镜像 tag 不只用 `latest`，有 commit SHA 或时间戳可追溯到具体版本？
- [ ] `.dockerignore` 排除了 `.git/`、`node_modules/`、`__pycache__/`、`.env`？

### 健康检查

- [ ] 后端有 `/health` 端点，开销低，不查外部依赖？
- [ ] K8s Deployment 配置了 liveness probe（防死进程不重启）？
- [ ] K8s Deployment 配置了 readiness probe（防未就绪收到流量）？
- [ ] 前端（如有）配置了 liveness + readiness probe（至少检查根路径 `/`）？
- [ ] probe 参数合理？（initialDelaySeconds 足够应用启动，periodSeconds 不过于频繁）

### 密钥安全

- [ ] 所有 API Key、密码、Token 通过 K8s Secret 或环境变量注入，不硬编码在代码或镜像中？
- [ ] Secret YAML 不在 git 仓库中？（`.gitignore` 包含 `secret*.yaml`）
- [ ] `.env` 真实文件不在 git 中，仅提交 `.env.example` 模板？
- [ ] ConfigMap（非敏感）和 Secret（敏感）明确分离？

### 资源限制

- [ ] Deployment 定义了 `resources.requests`（调度保证）和 `resources.limits`（防失控）？
- [ ] CPU/Memory limits 合理？（不过度分配导致 OOM，不过少导致 throttle）

### 部署可控

- [ ] 有部署脚本（`deploy.sh`），不依赖手动 `kubectl edit` 或 `kubectl apply` 裸命令？
- [ ] 部署脚本校验 kubectl context，防止误操作生产环境？
- [ ] 至少有一个非生产环境（test），test/production 配置完全分离（独立目录或 values 文件）？
- [ ] 部署后能在 60 秒内确认服务是否正常（health check 或 smoke test）？

---

## P1 — 工程基线

> 上线后应尽快补齐，避免运维债务累积。

### CI 门禁

- [ ] PR 触发 lint 检查（ruff/eslint/prettier 等），失败阻断合并？
- [ ] PR 触发单元测试，失败阻断合并？
- [ ] 镜像构建有 CI 流程（自动或手动触发），不依赖开发者本地构建？
- [ ] CI pipeline 步骤可见且确定性（不是黑盒脚本）？

### 镜像标签与元数据

- [ ] 镜像 tag 含 commit SHA 或 `YYYYMMDD.HHMM-{sha}` 格式，可追溯？
- [ ] 构建时注入元数据（`GIT_COMMIT`、`GIT_BRANCH`、`BUILD_TIME`、`VERSION`）？
- [ ] 运行中的服务可以查询自身版本（通过 health 端点或环境变量）？

### 配置管理

- [ ] 有 `.env.example` 模板，列出所有环境变量、类型、是否必须、默认值？
- [ ] 环境差异通过独立的 ConfigMap/Secret 文件管理，不在代码中写 `if env == "production"`？
- [ ] 敏感配置（Secret）在本地开发时通过 symlink 指向 repo 外的安全目录？

### 回滚能力

- [ ] `kubectl rollout undo` 或 `deploy.sh --tag <old>` 可回退到上一版本？
- [ ] 镜像 registry 保留至少上一个可用版本的镜像？
- [ ] 数据库迁移（如有）向后兼容，回滚不需要 downgrade migration？

### 网络配置

- [ ] Service 类型与暴露方式匹配？（内部 → ClusterIP，内网 → LoadBalancer 内网 IP，外网 → Ingress）
- [ ] LoadBalancer 如需内网访问，确认使用内网 LB（annotation 指定内网 subnet）？
- [ ] 如有 Ingress，路由规则覆盖所有需要暴露的路径？

### deploy/ 目录结构

- [ ] `deploy/` 目录按环境分离，结构清晰？
- [ ] 每个环境有独立的部署脚本和配置，不靠运行时参数切环境？
- [ ] Dockerfile 集中管理在 `deploy/docker/`？

---

## P2 — 成熟度提升

> 团队有余力时推进，提升部署效率和安全性。

### 部署追踪

- [ ] 部署状态记录在 ConfigMap 或外部系统（commit hash、时间戳、操作人）？
- [ ] 部署事件能在日志或监控面板中看到？

### 分支策略

- [ ] main → staging → production 流转清晰，有分支保护规则？
- [ ] production → main 有自动回同步（防止分叉）？
- [ ] PR label 或路径匹配驱动部署（显式控制，不是每次 push 都触发）？

### 部署自动化

- [ ] PR 合并后自动触发部署（或至少自动触发镜像构建）？
- [ ] 部署脚本支持 `--dry-run` 或 `--render` 预览变更？

### 部署后验证

- [ ] Smoke test 在部署后自动执行（health + 至少一个关键业务路径）？
- [ ] 部署失败时自动回滚或至少发出告警？

### 多副本与高可用

- [ ] 无状态服务 Deployment replicas ≥ 2？
- [ ] 有状态服务（单副本）使用 Recreate 策略而非 Rolling？
- [ ] 滚动更新配置了 `maxSurge` 和 `maxUnavailable`？

### 本地开发环境

- [ ] `deploy/local/` 有一键启动脚本？
- [ ] 支持 mock 模式（不依赖外部服务即可跑通核心流程）？
- [ ] local 环境支持 SQLite/in-memory 替代外部数据库（快速迭代）？

---

## 条件触发

以下检查仅在服务满足条件时适用：

### 前后端分离 + 外网暴露

> 触发条件：项目包含前端（Next.js/React）+ 后端（FastAPI/Express），且需要外网访问。

- [ ] Ingress 路由规则正确分流？（`/api/*` → backend，`/*` → frontend）
- [ ] Ingress Controller 独立部署（不依赖集群默认 controller）？
- [ ] SSE/WebSocket 场景：`proxy-read-timeout` ≥ 600s，`proxy-buffering: off`？
- [ ] 大文件上传场景：`proxy-body-size` ≥ 业务需要？
- [ ] 前端环境变量策略：构建时注入的 `NEXT_PUBLIC_*` 不含环境特定值（"build once, deploy anywhere"）？
- [ ] 前端 API 调用使用相对路径（通过 Ingress 反代），不硬编码后端地址？

### 共享文件系统

> 触发条件：多实例或跨服务共享文件（NAS 或 vePFS）。

- [ ] PV/PVC 配置正确，accessMode 为 `ReadWriteMany`？
- [ ] 挂载点区分只读（input/config）和读写（sessions/output）？
- [ ] 使用 subPath 隔离不同服务的数据目录？
- [ ] test 和 production 使用不同的 subPath（防止测试污染生产数据）？
- [ ] NAS vs vePFS 选型合理？（NAS：通用文件共享 + NFS 兼容；vePFS：高性能计算 + 大文件 + GPU 节点）

### 数据库迁移

> 触发条件：服务有数据库，且 schema 会随版本变更。

- [ ] 使用迁移工具（Alembic/Flyway/Prisma/golang-migrate），不手动 DDL？
- [ ] 迁移作为 K8s Job 在部署前独立执行，不嵌入应用启动流程？
- [ ] Job 有 backoffLimit 和超时，失败不阻塞无限重试？
- [ ] 迁移完成后 Job 自动清理？
- [ ] 有备份脚本在迁移前执行（或至少文档化手动备份步骤）？
- [ ] 迁移脚本向后兼容（新代码能跑老 schema，支持先迁移再部署）？

### 定时任务 (CronJob)

> 触发条件：服务有定时执行的批处理任务。

- [ ] CronJob 配置了 `concurrencyPolicy: Forbid`（防止重叠执行）？
- [ ] CronJob 有 `activeDeadlineSeconds`（超时自动终止）？
- [ ] CronJob 保留历史记录（`successfulJobsHistoryLimit` + `failedJobsHistoryLimit`）？
- [ ] CronJob 的资源限制独立配置（可能比常驻服务需要更多内存）？
- [ ] CronJob 使用与主服务相同的镜像和 volume 挂载？
