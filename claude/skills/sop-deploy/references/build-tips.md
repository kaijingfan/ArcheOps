# Deploy Build Tips

> 按优先级排列：先满足上线门槛，再补工程基线，最后按需提升成熟度。
> 所有模式来自 InfoAgent、ChatFold-MVP、nanocc 三个真实生产项目。

---

## 1. deploy/ 目录结构

一个服务的部署资产应该集中管理在 `deploy/` 目录下，按环境分离：

### 前后端分离 Web 应用（InfoAgent / ChatFold-MVP 模式）

```text
deploy/
├── docker/
│   ├── Dockerfile.backend          # 后端镜像（多阶段：构建 → 运行）
│   ├── Dockerfile.web              # 前端镜像（deps → build → run）
│   └── Dockerfile.ci-cd-trigger    # CI/CD 辅助镜像（可选，含 kubectl + gh）
├── k8s/
│   └── environments/
│       ├── volc-test/
│       │   ├── deploy.sh           # 一键部署脚本（构建 + 推送 + 迁移 + 更新）
│       │   ├── init-deploy.sh      # 首次部署（创建 namespace + secret + PVC）
│       │   ├── backend-deployment.yaml
│       │   ├── web-deployment.yaml
│       │   ├── backend-service.yaml
│       │   ├── web-service.yaml
│       │   ├── ingress.yaml        # 外网暴露（路由规则 + 超时配置）
│       │   ├── configmap.yaml      # 非敏感配置
│       │   ├── secret.yaml.example # 敏感配置模板（真实文件不入 git）
│       │   ├── migration-job.yaml  # 数据库迁移 Job 模板（可选）
│       │   ├── pvc.yaml            # 持久存储（NAS / vePFS）
│       │   └── README.md           # 该环境的部署说明
│       └── volc-production/
│           └── ...                 # 同结构，不同配置值
├── local/
│   ├── deploy.sh                   # 本地一键启动
│   ├── .env.local.example          # 本地环境变量模板
│   └── docker-compose.yml          # 可选，本地多服务编排
└── scripts/
    └── ci-cd/
        ├── check-backend-changes.sh   # 判断是否需要部署后端
        ├── check-web-changes.sh       # 判断是否需要部署前端
        └── update-deploy-state.sh     # 记录部署状态到 ConfigMap
```

### 纯后端服务（nanocc 模式）

```text
deploy/
├── docker/
│   └── Dockerfile                  # 单 Dockerfile（可能含多语言构建）
├── k8s/
│   └── environments/
│       ├── volc-test/
│       │   ├── deploy.sh
│       │   ├── deployment.yaml
│       │   ├── service.yaml        # LoadBalancer（内网 IP）
│       │   ├── configmap.yaml
│       │   ├── vepfs-static-pv-pvc.yaml  # vePFS 挂载
│       │   └── README.md
│       └── volc-production/
│           └── ...
├── online-service/                 # ML Platform 部署（可选，与 K8s 并行）
│   └── environments/
│       └── volc-production/
│           ├── deploy.sh           # envsubst 渲染 + volc CLI 部署
│           └── deployment.yaml     # 模板，用 ${VAR} 占位
└── local/
    ├── deploy.sh
    └── docker-compose.yml
```

**关键原则**：

- 每个环境一个独立目录，不靠运行时参数切换
- `deploy.sh` 是唯一入口，封装所有步骤（构建、推送、迁移、更新、验证）
- Secret 模板（`.example`）入 git，真实 Secret 不入 git
- 本地开发用 `deploy/local/`，与 K8s 环境完全隔离

---

## 2. Dockerfile 模式

### 后端（Python / FastAPI）

```dockerfile
# 多阶段构建：只保留运行时依赖
FROM python:3.11-slim AS runtime

# 构建元数据
ARG GIT_COMMIT=unknown
ARG GIT_BRANCH=unknown
ARG BUILD_TIME=unknown
ARG VERSION=0.0.0

# 非 root 用户
RUN groupadd -g 1001 app && useradd -u 1001 -g app -m app

# 依赖安装（利用 Docker 缓存层）
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt

# 应用代码
COPY backend/ /app/
WORKDIR /app

# 写入构建信息
RUN echo "{\"commit\":\"${GIT_COMMIT}\",\"branch\":\"${GIT_BRANCH}\",\"time\":\"${BUILD_TIME}\",\"version\":\"${VERSION}\"}" > .build-info.json

USER app
EXPOSE 8000
HEALTHCHECK CMD curl -f http://localhost:8000/api/v1/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 前端（Next.js）

```dockerfile
# 三阶段：deps → build → run
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# "Build once, deploy anywhere" — 不在构建时注入环境特定值
ENV NEXT_PUBLIC_API_BASE_URL=""
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
RUN addgroup -g 1001 -S app && adduser -S -u 1001 app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

USER app
EXPOSE 3000
HEALTHCHECK CMD node -e "http.get('http://localhost:3000/', r => r.statusCode === 200 ? process.exit(0) : process.exit(1))"
CMD ["node", "server.js"]
```

**要点**：

- `NEXT_PUBLIC_*` 构建时不含环境特定值（API URL 留空，通过 Ingress 反代）
- 三阶段分离：deps 层利用缓存、builder 编译、runner 只含产物
- 生产环境 `npm ci`（锁版本），不用 `npm install`

---

## 3. K8s Deployment 模板

### 后端 Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp-backend
  namespace: myapp
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: backend
          image: registry.example.com/myapp/backend:TAG
          ports:
            - containerPort: 8000
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: 1000m
              memory: 1Gi
          livenessProbe:
            httpGet:
              path: /api/v1/health
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 30
            timeoutSeconds: 10
            failureThreshold: 5
          readinessProbe:
            httpGet:
              path: /api/v1/health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
          envFrom:
            - configMapRef:
                name: myapp-config
            - secretRef:
                name: myapp-secrets
                optional: true
      securityContext:
        runAsUser: 1001
        runAsGroup: 1001
```

**probe 参数指南**：

| 参数 | liveness | readiness | 说明 |
|------|---------|-----------|------|
| initialDelaySeconds | 30-60 | 10-30 | liveness 宽松（防启动慢误杀），readiness 紧凑（尽早接流量） |
| periodSeconds | 30 | 10 | liveness 低频（减少开销），readiness 高频（快速发现） |
| timeoutSeconds | 10 | 5 | |
| failureThreshold | 5 | 3 | liveness 容忍更多失败（避免误重启） |

---

## 4. deploy.sh 脚本模式

一个生产级 deploy.sh 应该包含以下步骤：

```bash
#!/usr/bin/env bash
set -euo pipefail

# === 0. 环境校验 ===
EXPECTED_CONTEXT="cluster-myapp-test"
CURRENT_CONTEXT=$(kubectl config current-context)
if [[ "$CURRENT_CONTEXT" != "$EXPECTED_CONTEXT" ]]; then
  echo "ERROR: kubectl context is '$CURRENT_CONTEXT', expected '$EXPECTED_CONTEXT'"
  echo "Run: kubectl config use-context $EXPECTED_CONTEXT"
  exit 1
fi

NAMESPACE="myapp"
REGISTRY="spx-cn-shanghai.cr.volces.com/myapp"
TAG="${1:-$(date +%Y%m%d.%H%M)-$(git rev-parse --short HEAD)}"

# === 1. 构建镜像 ===
echo "Building backend image..."
docker build -t "$REGISTRY/backend:$TAG" \
  --build-arg GIT_COMMIT=$(git rev-parse HEAD) \
  --build-arg GIT_BRANCH=$(git rev-parse --abbrev-ref HEAD) \
  --build-arg BUILD_TIME=$(date -u +%Y-%m-%dT%H:%M:%SZ) \
  -f deploy/docker/Dockerfile.backend .

echo "Pushing..."
docker push "$REGISTRY/backend:$TAG"

# === 2. 数据库迁移（如需要）===
echo "Running migration..."
kubectl -n "$NAMESPACE" delete job myapp-migration --ignore-not-found
# 替换 Job 模板中的 image tag，创建并等待完成
sed "s|IMAGE_TAG|$REGISTRY/backend:$TAG|" migration-job.yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" wait --for=condition=complete job/myapp-migration --timeout=90s
kubectl -n "$NAMESPACE" delete job myapp-migration

# === 3. 更新 Deployment ===
echo "Updating deployment..."
kubectl -n "$NAMESPACE" set image deployment/myapp-backend backend="$REGISTRY/backend:$TAG"
kubectl -n "$NAMESPACE" rollout status deployment/myapp-backend --timeout=300s

# === 4. 部署后验证 ===
echo "Verifying..."
sleep 5
HEALTH=$(kubectl -n "$NAMESPACE" exec deploy/myapp-backend -- curl -s http://localhost:8000/api/v1/health)
echo "Health: $HEALTH"

echo "Deploy complete: $TAG"
```

**关键安全措施**：

1. **Context 校验**：第一步就检查 kubectl context，防止部署到错误集群
2. **镜像 tag 含 commit**：`YYYYMMDD.HHMM-{sha}`，可追溯
3. **迁移独立执行**：K8s Job，有超时，完成后清理
4. **部署后验证**：`rollout status` 等待就绪 + health check 确认

---

## 5. 网络暴露策略

### 选型指南

| 场景 | Service 类型 | 说明 |
|------|-------------|------|
| 服务间内部调用 | ClusterIP | 默认，集群内 DNS 访问 |
| 内网其他服务访问 | LoadBalancer（内网） | annotation 指定内网 subnet |
| 外网用户访问 | Ingress | HTTP 路由 + TLS 终止 |

### 前后端分离 Ingress 配置

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp-ingress
  annotations:
    # SSE/长连接必须配置
    nginx.ingress.kubernetes.io/proxy-read-timeout: "600"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "600"
    nginx.ingress.kubernetes.io/proxy-buffering: "off"
    # 大文件上传
    nginx.ingress.kubernetes.io/proxy-body-size: "50m"
spec:
  ingressClassName: myapp-nginx
  rules:
    - http:
        paths:
          - path: /api/v1
            pathType: Prefix
            backend:
              service:
                name: myapp-backend
                port:
                  number: 8000
          - path: /
            pathType: Prefix
            backend:
              service:
                name: myapp-web
                port:
                  number: 3000
```

### 纯后端内网 LoadBalancer

```yaml
apiVersion: v1
kind: Service
metadata:
  name: myapp
  annotations:
    # VolcEngine 内网 LB 注解（根据云厂商调整）
    service.beta.kubernetes.io/volcengine-loadbalancer-subnet-id: "subnet-xxx"
    service.beta.kubernetes.io/volcengine-loadbalancer-address-type: "private"
spec:
  type: LoadBalancer
  ports:
    - port: 8080
      targetPort: 8080
  selector:
    app: myapp
```

---

## 6. 共享存储挂载

### NAS（通用文件共享）

适用场景：日志归档、输出文件、跨服务共享数据。通过标准 NFS PVC 挂载。

```yaml
# PVC
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: myapp-outputs
spec:
  accessModes: [ReadWriteMany]
  resources:
    requests:
      storage: 200Gi
  storageClassName: nas
```

### vePFS（高性能共享）

适用场景：GPU 计算节点共享模型权重/输入数据，高吞吐大文件读写。通过静态 PV + PVC 挂载。

```yaml
# 静态 PV（绑定已有 vePFS 实例）
apiVersion: v1
kind: PersistentVolume
metadata:
  name: myapp-vepfs-pv
spec:
  capacity:
    storage: 20Gi
  accessModes: [ReadWriteMany]
  csi:
    driver: vepfs.csi.volcengine.com
    volumeHandle: vepfs-xxx
    volumeAttributes:
      fsid: "vepfs-xxx"
      mountServiceID: "mount-xxx"
      securityGroupID: "sg-xxx"
---
# PVC 绑定
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: myapp-vepfs-pvc
spec:
  accessModes: [ReadWriteMany]
  resources:
    requests:
      storage: 20Gi
  volumeName: myapp-vepfs-pv
```

**挂载隔离原则**：

```yaml
# Deployment 中的 volumeMounts
volumeMounts:
  - name: vepfs
    mountPath: /data/input      # 只读：共享配置/模型
    subPath: myapp/input
    readOnly: true
  - name: vepfs
    mountPath: /data/sessions   # 读写：会话数据
    subPath: myapp/sessions     # test 环境用 myapp-test/sessions

volumes:
  - name: vepfs
    persistentVolumeClaim:
      claimName: myapp-vepfs-pvc
```

**NAS vs vePFS 选型**：

| 维度 | NAS | vePFS |
|------|-----|-------|
| 协议 | NFS | POSIX（自研） |
| 吞吐 | 中等 | 高（适合大文件、GPU 节点） |
| 场景 | 日志、输出文件、一般共享 | 模型权重、计算 I/O、高并发读写 |
| 挂载 | 动态 PVC（StorageClass） | 静态 PV（绑定已有实例） |
| 计费 | 按容量 | 按实例规格 |
| 适合 | 通用 Web 应用 | AI/Science 计算服务 |

---

## 7. ConfigMap / Secret 分离

```yaml
# configmap.yaml — 非敏感配置（入 git）
apiVersion: v1
kind: ConfigMap
metadata:
  name: myapp-config
data:
  ENVIRONMENT: "test"
  LOG_LEVEL: "INFO"
  DATABASE_POOL_SIZE: "10"
  REDIS_HOST: "redis.myapp.svc.cluster.local"

---
# secret.yaml.example — 模板（入 git，值留空或用占位符）
apiVersion: v1
kind: Secret
metadata:
  name: myapp-secrets
type: Opaque
data:
  DATABASE_URL: "<base64-encoded>"
  API_KEY: "<base64-encoded>"
  JWT_SECRET: "<base64-encoded>"
```

**本地开发的 Secret 管理**：

```bash
# 方案：symlink 到 repo 外的安全目录
# deploy/local/.env.local → /path/to/secrets/myapp/.env.local
ln -s /path/to/secrets/myapp/.env.local deploy/local/.env.local
```

---

## 8. 回滚

### 快速回滚（30 秒内）

```bash
# 方式 1：K8s 原生回滚到上一版本
kubectl rollout undo deployment/myapp-backend -n myapp

# 方式 2：指定已知好的镜像 tag
./deploy.sh --tag 20260315.1430-a1b2c3d

# 方式 3：回滚到特定 revision
kubectl rollout history deployment/myapp-backend -n myapp  # 查看历史
kubectl rollout undo deployment/myapp-backend --to-revision=3 -n myapp
```

### 数据库迁移回滚

数据库迁移要求向后兼容（新 schema 能被老代码使用）。如果必须回滚 schema：

```bash
# 1. 先备份
./deploy/scripts/backup-before-migration.sh

# 2. 回滚 migration
kubectl -n myapp exec deploy/myapp-backend -- alembic downgrade -1

# 3. 回滚应用
kubectl rollout undo deployment/myapp-backend -n myapp
```

---

## 9. 分支与发布策略

### 推荐流程

```text
feature/* → PR → main (stable)
                   ↓ PR merge (with deploy label)
                 staging
                   ↓ CI pipeline (build + test + deploy to test)
                 确认无误
                   ↓ promote (manual or auto)
                 production
                   ↓ auto-sync (GitHub Actions)
                 main
```

### PR Label 驱动部署（InfoAgent 模式）

```text
deploy:full            → 部署前端 + 后端
deploy:backend-only    → 只部署后端
deploy:web-only        → 只部署前端
deploy:skip            → 跳过部署
```

优势：显式控制，不是每次 push 都触发部署。CI 脚本根据 label 决定构建范围。

---

## 10. 定时任务 (CronJob)

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: myapp-daily-job
spec:
  schedule: "45 7 * * *"              # UTC，注意时区转换
  concurrencyPolicy: Forbid            # 禁止重叠执行
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      activeDeadlineSeconds: 3600      # 1 小时超时
      backoffLimit: 1
      template:
        spec:
          containers:
            - name: job
              image: registry.example.com/myapp/backend:TAG
              command: ["python", "scripts/schedulers/run_daily_job.py", "--once"]
              resources:
                requests:
                  cpu: 500m
                  memory: 1Gi
                limits:
                  cpu: 1000m
                  memory: 2Gi          # CronJob 可能比常驻服务需要更多内存
              envFrom:
                - configMapRef:
                    name: myapp-config
                - secretRef:
                    name: myapp-secrets
          restartPolicy: Never
          # 共享与主服务相同的 volume 挂载
          volumes: ...
```

**注意事项**：

- `schedule` 是 UTC 时间，中国时间 -8 小时（如北京 15:45 → UTC 07:45）
- `concurrencyPolicy: Forbid` 防止任务堆积
- `activeDeadlineSeconds` 防止任务挂死
- CronJob 复用主服务镜像，但资源限制独立配置（批处理可能需要更多内存）
- `--once` 模式：执行一次就退出，适合 CronJob（区别于常驻 scheduler）

---

## 11. 条件模块与实战示例

根据服务形态，继续加载这些专项内容：

- 前后端分离 / 外网访问 / SSE： [conditional-ingress.md](conditional-ingress.md)
- NAS / vePFS / 多实例共享文件： [conditional-shared-storage.md](conditional-shared-storage.md)
- 数据库 schema 变更： [conditional-migration.md](conditional-migration.md)
- 定时批处理 / CronJob： [conditional-cronjob.md](conditional-cronjob.md)

实战参考：

- [examples/deploy-script-safety.md](examples/deploy-script-safety.md)
- [examples/migration-job-rollout.md](examples/migration-job-rollout.md)
