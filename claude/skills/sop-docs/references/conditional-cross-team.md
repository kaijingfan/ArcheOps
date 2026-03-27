# 条件触发：Cross-Team Cooperation / Frontend-Backend / Multi-Role Teams

> 触发条件：项目由多个角色共同维护，例如前后端、算法、平台、运维、产品或外部协作团队。

## 审计时额外检查

- [ ] 是否有清晰的接口契约文档，而不是口头同步？
- [ ] 是否定义了谁维护什么文档、谁对什么接口或流程负责？
- [ ] Mock、联调、发布配合、回滚协作是否有固定流程？
- [ ] 历史合作约定是否标明现行状态，避免新成员误读旧流程？

## 建设建议

### cooperation/ 最小内容

- `cooperation/README.md`：角色、边界、当前协作方式
- `cooperation/api_contract.md`：字段、错误码、版本策略
- `cooperation/release_handoff.md`：谁在什么时候确认什么

### 建议明确的事项

- 接口 owner
- Mock 数据来源
- 联调顺序
- 出问题时谁 first response
- 文档更新责任归属

## 常见误区

- 接口约定只存在聊天记录里
- 文档写了“前端负责联调”，但没有写何时交付 mock 或 schema
- 历史方案和现行方案混在一起，没有状态标记
