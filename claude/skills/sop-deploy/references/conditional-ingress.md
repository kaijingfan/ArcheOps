# 条件触发：Ingress / Frontend + Backend / SSE

> 触发条件：服务需要外网 HTTP 访问，或者前后端分离并通过 Ingress 做统一路由。

## 审计时额外检查

- [ ] 路由是否明确区分前端路径和 API 路径，而不是依赖模糊 rewrite？
- [ ] `ingressClassName` 是否显式指定，避免依赖集群默认 controller？
- [ ] TLS 终止、域名绑定、重定向策略是否明确？
- [ ] SSE / WebSocket / 长连接场景是否配置了足够的 timeout，并关闭错误的 buffering？
- [ ] 前端是否通过相对路径访问 API，而不是在构建阶段硬编码后端地址？
- [ ] 大文件上传场景是否配置了 `proxy-body-size` 等限制？

## 建设建议

### 路由原则

- `/api/*` 指向 backend
- `/` 或 `/*` 指向 frontend
- 不要把前端构建产物里写死 test / prod API 地址

### SSE / 长连接重点

- `proxy-read-timeout` >= 600s
- `proxy-send-timeout` >= 600s
- `proxy-buffering: "off"`

### 最小验证

部署后至少做这些 smoke checks：

1. 访问首页返回 200
2. 访问健康检查 API 返回 200
3. SSE 路径能建立长连接并持续一段时间
4. 大文件上传场景在预期大小下成功

## 常见误区

- 前端和后端都暴露在不同公网域名，但没有统一认证 / CORS 策略
- 构建时写死后端 API 域名，导致“build once, deploy anywhere”失效
- SSE 只在本地能用，经过 Ingress 后被 buffering 或 timeout 打断
