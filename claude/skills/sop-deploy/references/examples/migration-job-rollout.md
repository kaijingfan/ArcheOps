# 实战：把数据库迁移从“应用启动顺手执行”改成独立 Job

## 场景

一个后端服务最初在应用启动时自动执行 migration：

- 单副本时偶尔能工作
- 多副本 rollout 时，多个 Pod 会同时尝试升级 schema
- 一旦 migration 慢或失败，readiness 会一直不过，发布过程不可控

这个模式在生产上很脆弱，因为它把“schema 变更”和“应用启动”绑死了。

## 重构前

```python
# app startup
def on_startup():
    run_migrations()
    start_server()
```

问题：

- 多副本并发执行 migration
- migration 失败会让服务启动过程不透明
- 难以做“先迁移、后 rollout、再验证”的清晰流程

## 重构目标

把 migration 抽成独立的 K8s Job：

1. 镜像先构建并推送
2. migration job 单独执行
3. 成功后才 rollout deployment
4. 失败则阻断发布

## 重构后

### migration-job.yaml

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: myapp-migration
spec:
  backoffLimit: 1
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migration
          image: IMAGE_TAG
          command: ["alembic", "upgrade", "head"]
          envFrom:
            - secretRef:
                name: myapp-secrets
            - configMapRef:
                name: myapp-config
```

### deploy.sh 片段

```bash
kubectl -n "$NAMESPACE" delete job myapp-migration --ignore-not-found
sed "s|IMAGE_TAG|$REGISTRY/backend:$TAG|" deploy/k8s/migration-job.yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" wait --for=condition=complete job/myapp-migration --timeout=120s
kubectl -n "$NAMESPACE" delete job myapp-migration

kubectl -n "$NAMESPACE" set image deployment/myapp-backend backend="$REGISTRY/backend:$TAG"
kubectl -n "$NAMESPACE" rollout status deployment/myapp-backend --timeout=300s
```

## 效果

- migration 生命周期可见、可等待、可失败退出
- deployment rollout 和 schema 变更分离
- 多副本场景下不再发生多个 Pod 抢着升级 schema
- 失败路径更清晰，也更容易加备份和回滚动作

## 关键原则

1. migration 是发布步骤，不是应用启动副作用
2. migration 失败必须阻断 rollout
3. schema 变更尽量向后兼容，给回滚留空间
