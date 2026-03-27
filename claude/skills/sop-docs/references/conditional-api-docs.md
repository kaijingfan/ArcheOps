# 条件触发：API Docs / SDK / Example Scripts

> 触发条件：项目对外暴露 API、SDK、CLI，或者需要通过示例脚本演示调用方式。

## 审计时额外检查

- [ ] API 文档是否优先自动生成，而不是手工维护 endpoint 列表？
- [ ] 是否有面向外部调用者的最小示例，而不仅是接口字段表？
- [ ] 错误码、鉴权方式、分页、限流、重试建议是否有文档？
- [ ] SDK / CLI 的安装方式、版本兼容性、最小示例是否清晰？
- [ ] example scripts 是否真正调用当前 API，而不是过时伪代码？

## 建设建议

### 最少要有的内容

- OpenAPI / Swagger / Redoc 或等价自动化文档入口
- 1 个最简 happy-path 调用示例
- 1 个错误处理或鉴权失败示例
- `examples/README.md` 索引

### 推荐结构

```text
docs/
└── developer/
    └── api_reference.md         # 如何访问自动生成文档、鉴权说明、常见错误

examples/
├── README.md
├── basic_call.py
└── auth_failure.py
```

### 常见误区

- API 文档只有 schema，没有运行方式和示例
- 示例脚本写死域名和 token
- 文档仍在描述旧接口，但代码已经改了
