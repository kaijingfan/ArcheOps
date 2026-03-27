# 条件触发：Shared Storage / NAS / vePFS

> 触发条件：多实例或多服务共享文件，或者 AI / Science 服务需要共享模型、输入、输出目录。

## 审计时额外检查

- [ ] 是否使用了正确的 access mode，例如 `ReadWriteMany`？
- [ ] 不同环境是否使用不同目录或 `subPath`，避免 test 污染 production？
- [ ] 共享目录是否按用途拆分为只读输入、读写会话、输出归档？
- [ ] Pod 权限、挂载路径和文件属主是否可预期？
- [ ] 是否有目录级隔离，防止多个服务写到同一路径？

## 建设建议

### 路径拆分

- `/data/input`：只读，共享模型 / 配置 / 数据集
- `/data/sessions`：读写，会话或中间文件
- `/data/output`：读写，结果归档

### 环境隔离

推荐通过 `subPath` 区分：

- `myapp-test/input`
- `myapp-test/sessions`
- `myapp-prod/input`
- `myapp-prod/sessions`

### 选型建议

- NAS：通用共享、NFS 兼容、日志 / 输出 / 轻量文件服务
- vePFS：大文件、高吞吐、GPU 节点共享、模型权重与科学计算

## 常见误区

- test 和 production 共用同一挂载目录
- 模型目录既做只读输入又做运行时写入
- volume 能挂上就算通过，没有考虑多实例并发写冲突
