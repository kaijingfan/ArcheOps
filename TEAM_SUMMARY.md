# Team Summary

## 这是什么

ArcheOps 现在是一套可直接交付的 AI skill 资产仓库，用来支持生产级 Web 服务的：

- 工程化审计
- 建设建议
- 测试治理
- 监控补强
- 部署规范
- 文档体系建设

它不是运行中的服务仓库，而是可安装、可验证、可复用的 skill/documentation 仓库。

## 当前状态

5 个核心 skill 当前都已经达到 `mature`：

| Skill | 状态 |
|------|------|
| `sop-build` | `mature` |
| `sop-test` | `mature` |
| `sop-monitor` | `mature` |
| `sop-deploy` | `mature` |
| `sop-docs` | `mature` |

## 这轮整理完成了什么

### 仓库层

- 补齐安装说明：`INSTALL.md`
- 补齐成熟度规则：`MATURITY_RUBRIC.md`
- 补齐发布摘要：`RELEASE_NOTES.md`
- 补齐最终审计：`FINAL_AUDIT.md`
- 补齐进度记录：`PROGRESS.md`

### 交付层

- 提供本地安装脚本：`scripts/install_local_skills.py`
- 提供结构校验脚本：`scripts/validate_skills.py`
- 接入 pre-commit 和 CI 校验入口

### 内容层

- `sop-monitor` / `sop-deploy` / `sop-docs` 从薄弱 `draft` 补强为可交付内容
- 三者都补齐了条件模块和实战示例
- 最终统一升级为 `mature`

## 现在怎么用

### 安装

```bash
python3 scripts/install_local_skills.py
```

### 校验

```bash
python3 scripts/validate_skills.py
```

### 阅读顺序

如果第一次接触这个仓库，建议按这个顺序看：

1. `README.md`
2. `INSTALL.md`
3. `MATURITY_RUBRIC.md`
4. `RELEASE_NOTES.md`
5. 具体 skill 的 `SKILL.md`

## 维护约定

后续维护时，至少遵守这几条：

1. 改 skill 结构后先跑 `python3 scripts/validate_skills.py`
2. 改成熟度前先对照 `MATURITY_RUBRIC.md`
3. 改 `manifest.yaml` 时同步检查 `README.md` 和 `SKILL.md`
4. 新增安装方式或入口时同步更新 `INSTALL.md` 和 `README.md`

## 当前非阻塞说明

- `pre-commit` 已在当前环境安装，并已成功跑通一次 `pre-commit run --all-files`
- 本地已经完成首个 commit、`v0.1.0` tag 和 GitHub 推送
- 当前 token 可用于 git push，但不足以通过 GitHub REST API 更新仓库 description/topics 或创建 GitHub Release

## 建议的下一步

如果要继续推进，最值得做的是：

1. 在 GitHub 网页上补仓库 description、topics 和 `v0.1.0` release
2. 后续每次 skill 升级都走 `MATURITY_RUBRIC.md` + `validate_skills.py`
3. 如果对外分享，优先引用 `RELEASE_NOTES.md`、`FINAL_AUDIT.md` 和本文件
