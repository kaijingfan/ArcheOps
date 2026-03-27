# ArcheOps

组织级 Web 服务工程化 SOP，以 AI skill 形式交付。

> 仓库定位：这是一个 **skill / 文档资产仓库**，不是可运行的 Web 服务。

## 这是什么

一组结构化的 AI skills，用于审计和指导生产级 Web 服务的工程化建设。每个 skill 支持两种模式：

- **audit**：对已有服务进行结构化审计，输出分优先级的发现和修复建议
- **build tips**：给出可落地的建设指南，包含代码示例和实战案例

## 安装与验证

安装到 Codex：

```bash
python3 scripts/install_local_skills.py
```

安装指定 skills：

```bash
python3 scripts/install_local_skills.py sop-build sop-test
```

校验仓库交付完整性：

```bash
python3 scripts/validate_skills.py
```

建议本地同时启用 pre-commit：

```bash
pre-commit install
pre-commit run --all-files
```

详细说明见 [INSTALL.md](./INSTALL.md)。

成熟度判定标准见 [MATURITY_RUBRIC.md](./MATURITY_RUBRIC.md)。

本轮整理摘要见 [RELEASE_NOTES.md](./RELEASE_NOTES.md)。

最终审计结论见 [FINAL_AUDIT.md](./FINAL_AUDIT.md)。

团队简明说明见 [TEAM_SUMMARY.md](./TEAM_SUMMARY.md)。

## 目标用户

生产经验有限的开发团队（尤其是 AI for Science 团队），帮助他们从"能跑"提升到"生产级"。

## Skills

```text
claude/skills/
├── sop-build/    # 服务架构与工程化建设（P0/P1/P2 分层，14 个实战示例）
├── sop-test/     # 测试体系建设（P0/P1/P2 分层，9 个实战示例）
├── sop-monitor/  # 监控与可观测性建设
├── sop-deploy/   # CI/CD 与部署规范建设
└── sop-docs/             # 项目文档规范建设
```

### sop-build（已完善）

覆盖：安全基础、输入校验、错误处理、代码组织、配置管理、API 设计、数据库、日志、外部依赖、运维就绪。

特点：

- **P0/P1/P2 分层**：上线门槛 → 工程基线 → 成熟度提升，团队知道先做什么
- **条件触发模块**：K8s/Redis/多副本、SSE 流式通信、分布式并发控制作为独立检查项，按需启用
- **14 个实战示例**：每个都有重构前后对比和具体代码（模块重组、多副本缓存、混合存储、配置管理、依赖抽象、日志解耦、Redis Key 管理、优雅关闭、并发安全、SSE 韧性、Protocol DI、三层存储、全局命名重构、资源隔离）

### sop-test（已完善）

覆盖：核心逻辑测试、认证与权限、API 错误覆盖、输入校验、Fixture 质量、Mock 边界、负面路径、CI 门禁、覆盖率。

特点：

- **P0/P1/P2 分层**：测试门槛 → 工程基线 → 成熟度提升
- **条件触发模块**：SSE/流式通信测试、分布式并发测试作为独立检查项，按需启用
- **技术栈特定**：pytest + Vitest + Playwright 的具体实践（conftest 分层、全局 Mock 收敛、E2E 环境隔离）
- **9 个实战示例**：来自 ChatFold-MVP、InfoAgent、nanocc 三个真实项目（架构守护、状态机、并发、Fixture 分层、SSE 连接、E2E 环境隔离、监控测试、SDK Stub、DAG 执行器）

### 其余 Skills（已完成成熟度收口）

- `sop-monitor`：已升级为 `mature`，包含 2 个条件模块和 3 个实战示例
- `sop-deploy`：已升级为 `mature`，包含 4 个条件模块和 2 个实战示例
- `sop-docs`：已升级为 `mature`，包含 2 个条件模块和 3 个实战示例

## 技能成熟度

| Skill | Maturity | Notes |
|------|----------|-------|
| `sop-build` | mature | 内容完整，含条件模块和实战示例 |
| `sop-test` | mature | 内容完整，含条件模块和实战示例 |
| `sop-monitor` | mature | 内容完整，含条件模块与实战示例 |
| `sop-deploy` | mature | 内容完整，含条件模块与实战示例 |
| `sop-docs` | mature | 内容完整，含条件模块与实战示例 |

`draft` / `mature` 的判定规则见 [MATURITY_RUBRIC.md](./MATURITY_RUBRIC.md)。

## 每个 Skill 的目录结构

```text
skill-name/
├── SKILL.md                        # Skill 定义（workflow、audit 维度、输出要求）
└── references/
    ├── audit-checklist.md          # 审计检查清单
    ├── build-tips.md               # 建设指南
    ├── stack-*.md                  # 技术栈特定检查（条件触发）
    ├── conditional-*.md            # 场景特定检查（条件触发）
    └── examples/                   # 实战示例（重构前后对比 + 代码）
```

## 设计原则

- **分优先级**：P0（上线门槛）→ P1（工程基线）→ P2（成熟度），不是所有东西都同等重要
- **条件触发**：技术栈特定和场景特定的检查项单独模块化，不假设所有服务都用 K8s + Redis
- **基于实战**：所有示例来自真实生产项目的重构经验，不是模板化建议
- **对小团队友好**：优先给出现实可落地的建议，不过度工程化
