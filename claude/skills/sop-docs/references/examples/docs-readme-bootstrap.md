# 实战：从文档散落状态补出一个真正可用的 docs/README.md

## 场景

一个项目随着迭代积累了十几份文档：

- 有的在根目录
- 有的在 `docs/`
- 有的叫 `deploy.md`
- 有的叫 `deployment_notes_v2.md`

结果是新人即使知道“项目有文档”，也不知道从哪里开始读。

## 问题

常见表现：

- README 只说“详见 docs/”，但 `docs/` 本身没有导航
- 文档命名风格混乱
- 新成员入门路径靠口头传
- 贡献者、运维、跨团队协作看的是同一堆文件

## 目标

先不求一次性把所有文档写完，先建立一个稳定入口：

1. `docs/README.md` 作为统一导航
2. 按受众分类
3. 给出“我下一步应该看什么”的路径

## 改造步骤

### 1. 先按受众分目录

```bash
mkdir -p docs/{developer,workflow,operations}
```

### 2. 建立 docs/README.md

```markdown
# MyProject Docs

## 文档导航

### 开发者
- [getting_started.md](./developer/getting_started.md) - 新人快速入门
- [architecture.md](./developer/architecture.md) - 系统结构

### 工作流
- [contributing.md](./workflow/contributing.md) - 如何提交改动
- [pr.md](./workflow/pr.md) - PR 规范

### 运维
- [deployment.md](./operations/deployment.md) - 如何部署

## 快速开始

1. 新成员先看 `developer/getting_started.md`
2. 要提代码先看 `workflow/contributing.md`
3. 要部署先看 `operations/deployment.md`
```

### 3. 把 README 接到 docs 导航

根 README 不再堆太多细节，而是保留入口：

```markdown
## 文档

详细文档见 [docs/README.md](./docs/README.md)
```

## 效果

- 文档不再是“有，但找不到”
- 新人和协作者知道第一步该看什么
- 后续补文档时，有稳定挂载点，不会继续散落

## 关键原则

1. 导航先于内容完备
2. 入口文档必须回答“下一步看哪里”
3. 受众分层比按文件类型平铺更有用
