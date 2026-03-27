# 实战：把“能跑”的 deploy.sh 补成“不会误伤生产”的部署入口

## 场景

一个团队已经有 `deploy.sh`，但它只是把几条命令串起来：

- 不校验 `kubectl context`
- 不区分 test / production
- 失败后没有明确停点
- rollout 完成就算成功，没有 smoke test

这种脚本在平时看起来省事，出事时风险很高，尤其是新同学或跨项目协作时。

## 重构前

```bash
#!/usr/bin/env bash
docker build -t registry.example.com/myapp/backend:latest .
docker push registry.example.com/myapp/backend:latest
kubectl apply -f deploy/k8s/deployment.yaml
kubectl rollout status deployment/myapp-backend -n myapp
```

问题：

- `latest` 不可追溯
- 可能在错误集群执行
- rollout 成功不代表服务可用
- 没有单独的迁移 / 回滚 / 验证阶段

## 重构目标

把部署入口变成“安全的唯一入口”，让它能：

1. 先校验环境
2. 使用可追溯 tag
3. 明确区分迁移、更新、验证
4. 出错时立即停止

## 重构后

```bash
#!/usr/bin/env bash
set -euo pipefail

EXPECTED_CONTEXT="cluster-myapp-test"
CURRENT_CONTEXT=$(kubectl config current-context)
if [[ "$CURRENT_CONTEXT" != "$EXPECTED_CONTEXT" ]]; then
  echo "ERROR: current context is '$CURRENT_CONTEXT', expected '$EXPECTED_CONTEXT'"
  exit 1
fi

NAMESPACE="myapp"
REGISTRY="registry.example.com/myapp"
TAG="${1:-$(date +%Y%m%d.%H%M)-$(git rev-parse --short HEAD)}"

docker build -t "$REGISTRY/backend:$TAG" \
  --build-arg GIT_COMMIT=$(git rev-parse HEAD) \
  -f deploy/docker/Dockerfile.backend .
docker push "$REGISTRY/backend:$TAG"

kubectl -n "$NAMESPACE" set image deployment/myapp-backend backend="$REGISTRY/backend:$TAG"
kubectl -n "$NAMESPACE" rollout status deployment/myapp-backend --timeout=300s

kubectl -n "$NAMESPACE" exec deploy/myapp-backend -- \
  curl -fsS http://localhost:8000/api/v1/health

echo "Deploy complete: $TAG"
```

## 进一步补强

如果服务有数据库迁移，再补一个单独阶段：

```bash
kubectl -n "$NAMESPACE" delete job myapp-migration --ignore-not-found
sed "s|IMAGE_TAG|$REGISTRY/backend:$TAG|" deploy/k8s/migration-job.yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" wait --for=condition=complete job/myapp-migration --timeout=120s
kubectl -n "$NAMESPACE" delete job myapp-migration
```

## 效果

- 部署 tag 可追溯
- 误操作生产环境的概率显著下降
- rollout 之后会马上做最小可用性确认
- 脚本本身更适合成为团队统一入口，而不是个人命令备忘录

## 关键原则

1. `deploy.sh` 是安全入口，不是命令拼盘
2. context 校验要放在第一步
3. rollout 成功不等于业务可用
4. 失败要尽早、明确地停下来
