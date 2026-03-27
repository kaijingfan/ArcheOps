# 条件触发：Database Migration

> 触发条件：服务有数据库，且部署可能包含 schema 变更、索引变更或数据修复。

## 审计时额外检查

- [ ] 是否使用迁移工具，而不是手工执行 DDL？
- [ ] 迁移是否作为独立步骤执行，而不是绑在应用启动里？
- [ ] migration job 是否有超时、失败退出和清理逻辑？
- [ ] 回滚时是否有“代码回滚但 schema 不兼容”的风险？
- [ ] 迁移前是否有备份或至少明确的手工备份 runbook？

## 建设建议

### 执行方式

优先模式：

1. build image
2. push image
3. run migration job
4. wait until complete
5. rollout application
6. smoke test

### 设计原则

- 新代码优先兼容旧 schema
- schema 迁移尽量做到向后兼容
- 破坏性变更拆成多次发布完成，不和业务代码一次性绑死

### 最小安全措施

- migration job 单独镜像 tag
- `backoffLimit` 和 timeout 显式配置
- 完成后自动清理 job
- 迁移失败立即阻断 rollout

## 常见误区

- 应用启动自动跑 migration，多个副本同时启动时发生竞争
- schema 改动和代码改动强耦合，一旦失败无法回滚
- 没有备份，出问题后只能现场修表
