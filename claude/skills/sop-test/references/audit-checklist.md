# Test Audit Checklist

> 本清单按优先级分层：P0 是上线门槛，P1 是工程基线，P2 是成熟度提升。
> 技术栈特定检查（pytest、Vitest、Playwright）见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)。
> 条件触发检查（SSE 测试、并发测试）见对应的 conditional-*.md。

---

## P0 — 上线门槛

> 不满足任何一项就不该上生产。

### 核心逻辑测试

- [ ] 核心业务规则是否有单元测试？（不是 utils 工具函数，是业务逻辑）
- [ ] 核心路径的测试是否覆盖了正常和异常分支？
- [ ] 测试是否验证行为而非实现细节？（断言结果，不断言调用顺序）

### 认证与权限测试

- [ ] 认证流程（登录、注册、token 刷新）是否有自动化测试？（不能 skip）
- [ ] 是否测试了 token 过期、无效 token、缺失 Authorization header 的场景？
- [ ] 用户只能访问自己的资源？（所有权校验测试）
- [ ] 是否有未保护端点的检测？（每个新端点默认需要认证）

### API 错误覆盖

- [ ] 主要 API 端点是否覆盖了 401/403/404/500 响应？
- [ ] 错误响应格式是否一致且机器可读？（统一 error schema）
- [ ] 错误断言是否精确？（不是 `assert status in (200, 400)` 这种模糊断言）

### 输入校验测试

- [ ] 是否测试了边界值？（空字符串、最大长度、零值、负数）
- [ ] 是否测试了非法输入？（特殊字符、路径穿越、SQL 注入尝试）
- [ ] 框架校验错误（如 Pydantic 422）是否有覆盖？

### 测试环境可复现

- [ ] 一条命令能跑全部测试？（不需要手动启动外部服务）
- [ ] 数据库测试有隔离策略？（事务回滚 / 临时数据库 / 容器化）
- [ ] 测试不依赖外部网络服务？（外部依赖有 mock 或 stub）

### 数据安全

- [ ] 测试代码中没有硬编码的真实密码、API Key、token？
- [ ] 测试数据不会泄漏到生产环境？（测试用独立的数据源）

> 参见 [examples/fixture-hierarchy.md](examples/fixture-hierarchy.md)、[examples/sdk-stubs-for-isolation.md](examples/sdk-stubs-for-isolation.md)。

---

## P1 — 工程基线

> 上线后应尽快补齐，避免测试债务累积。

### 集成测试

- [ ] 数据访问层（repository / DAO）是否有集成测试？
- [ ] 外部服务边界（API 调用、消息队列）是否有测试？
- [ ] API 集成测试是否验证了完整的请求→处理→响应链路？
- [ ] 前后端 API 契约是否有校验？（至少 schema 层面）

### Fixture 质量

- [ ] Fixture 是否可读、可复用？（不是每个测试文件重写一遍）
- [ ] Fixture 作用域是否合理？（session 级共享 vs function 级隔离）
- [ ] 测试之间是否有隐式共享状态？（一个测试的副作用影响另一个）
- [ ] 测试数据构造是否集中管理？（factory / builder / seed）

> 参见 [examples/fixture-hierarchy.md](examples/fixture-hierarchy.md)。

### Mock 边界

- [ ] Mock 是在 I/O 边界，而非业务逻辑层？
- [ ] 是否存在过度 mock？（mock 掉了被测对象本身的行为）
- [ ] Mock 对象的接口是否与真实对象一致？（接口变了 mock 也要更新）
- [ ] 外部依赖不可用时是否有 fallback 测试？

> 参见 [examples/sdk-stubs-for-isolation.md](examples/sdk-stubs-for-isolation.md)。

### 负面路径测试

- [ ] 外部依赖故障（数据库断连、Redis 超时、API 502）是否有测试？
- [ ] 部分失败场景（事务中断、半提交）是否有测试？
- [ ] 超时场景是否有测试？（请求超时、任务超时）
- [ ] 畸形输入（非法 JSON、编码错误）是否有测试？

### 测试组织

- [ ] 测试按层分目录？（unit/ integration/ e2e/）
- [ ] unit 测试目录结构是否 mirror 源码结构？（`arcanine/service/search.py` → `tests/unit/service/test_search.py`）
- [ ] 测试命名清晰表达意图？（`test_<行为>` 而非 `test_1`）
- [ ] 单个测试文件行数可控？（>500 行考虑拆分）
- [ ] 相关测试用 class 或 describe 分组？

### 测试可维护性

- [ ] 主 suite 中没有已知的 flaky test？（不稳定的测试隔离或标记）
- [ ] 测试是否确定性？（不依赖系统时间、随机数、执行顺序）
- [ ] 单元测试 suite 反馈是否快速？（< 2 分钟）
- [ ] 慢测试是否有标记？（`@pytest.mark.slow`、跳过条件）

### CI 门禁

- [ ] 测试在每个 PR 自动执行？
- [ ] 测试失败阻断合并？
- [ ] lint、type-check、test 是独立的 CI job？
- [ ] CI 测试环境与本地一致？（不存在"本地过 CI 不过"）

### 覆盖率

- [ ] 覆盖率有度量？（即使暂不设阈值）
- [ ] 覆盖率趋势可见？（不是只有数字没人看）
- [ ] 新代码有覆盖率门槛？（增量覆盖率）

---

## P2 — 成熟度提升

> 随服务规模和复杂度增长，按需引入。

### 架构守护测试 *(当架构决策需要强制执行)*

- [ ] 关键架构约束是否有测试守护？（如禁止的 import、唯一的定义点）
- [ ] 已删除的模块是否有防止重新引入的测试？

> 参见 [examples/architecture-guard-tests.md](examples/architecture-guard-tests.md)。

### 性能基线 *(当有延迟敏感路径)*

- [ ] 关键 API 的响应时间是否有基线？
- [ ] 性能回归是否可检测？（基准对比）

### 契约测试 *(当前后端独立部署)*

- [ ] 前后端 API schema 是否有自动化校验？
- [ ] schema 变更是否有 breaking change 检测？

### Flaky 治理 *(当测试套件规模 > 100)*

- [ ] 不稳定测试是否有隔离机制？（quarantine）
- [ ] 是否有 ownership 和修复 SLA？

### 跨浏览器 E2E *(当面向终端用户)*

- [ ] E2E 是否覆盖多个浏览器引擎？（至少 Chromium + Firefox/WebKit）
- [ ] 浏览器特定行为（如 SSE EventSource）是否有覆盖？

### 条件触发检查

- **涉及实时推送**（SSE/WebSocket）→ 见 [conditional-sse.md](conditional-sse.md)
- **涉及分布式锁 / 并发控制** → 见 [conditional-concurrency.md](conditional-concurrency.md)
- **使用 FastAPI + Next.js + pytest + Vitest** → 见 [stack-fastapi-nextjs.md](stack-fastapi-nextjs.md)

### AI/Science 服务 *(当服务涉及模型推理或科学计算)*

- [ ] 模型输出结构是否有 schema 校验？
- [ ] 是否有 golden dataset 覆盖核心场景？
- [ ] 回归阈值是否显式定义？（质量指标不能默默下降）
- [ ] 关键路径是否有成本和延迟检查？
- [ ] 长时间计算是否有 timeout 和 partial failure 测试？
