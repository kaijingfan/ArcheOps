# 示例：模块重组 — 从平铺到分层

## 问题

算法团队的代码通常是"能跑就行"的平铺结构：

```text
backend/app/
├── search/                 # 搜索逻辑
│   ├── arxiv_search.py     # 混合了 HTTP 请求、解析、业务逻辑
│   ├── wechat_search.py
│   └── ...
├── analysis/               # 分析逻辑
│   └── report_generator.py
├── lark/                   # 第三方集成
├── processors/             # 数据处理
├── main.py
└── api/v1/endpoints/       # API 路由
```

问题：

- `search/` 模块同时做 HTTP 请求、HTML 解析、业务逻辑、数据存储
- 没有 feature 概念，所有功能平铺，互相耦合
- `processors/` 和 `search/` 职责不清，有些处理逻辑在 search 里，有些在 processor 里
- 定时任务代码和 API 代码混在一起

## 重构后

```text
backend/app/
├── main.py                     # 应用入口
├── api/v1/endpoints/           # 纯 transport 层
│   ├── search/
│   │   ├── multi_source.py     # 多源搜索 API
│   │   ├── arxiv.py            # 单源 API
│   │   └── ...
│   ├── reports.py
│   └── auth.py
├── core/                       # 核心领域逻辑（可独立测试）
│   ├── search/                 # 数据获取
│   │   ├── fetchers/           # I/O 抽象层（新增）
│   │   │   ├── local/          # 直连实现
│   │   │   └── proxy/          # 代理实现
│   │   ├── arxiv_search.py     # 业务逻辑（不含 I/O）
│   │   └── wechat/
│   │       ├── wechat_crawler.py
│   │       └── wechat_search.py
│   ├── analysis/               # 分析引擎
│   │   ├── content_scorer.py
│   │   ├── report_generator.py
│   │   └── daily_news/
│   ├── tasks/                  # 后台任务基础设施
│   ├── monitoring/             # 监控基础设施
│   └── lark/                   # 平台集成
├── features/                   # 业务功能模块（新增）
│   ├── multi_source_search/
│   │   ├── search_executor.py  # 编排多源搜索
│   │   └── task_manager.py     # 任务生命周期
│   ├── authentication/
│   ├── scheduled_crawling/
│   │   └── schedulers.py
│   └── lark_daily_news/
├── models/                     # ORM 模型
├── repositories/               # 数据访问层（新增）
│   └── source_document_repository.py
├── services/                   # 跨 feature 共享服务
├── config/
│   ├── settings.py
│   └── logging.py
├── db/
└── utils/
```

## 关键变化

### 1. 引入 `core/` 和 `features/` 分离

```text
# 重构前：API handler 直接调用搜索和分析
endpoints/multi_source.py → search/arxiv_search.py → (HTTP + 解析 + 存储)

# 重构后：API handler → feature 编排 → core 逻辑 → fetcher I/O
endpoints/multi_source.py
  → features/multi_source_search/search_executor.py  # 编排
    → core/search/arxiv_search.py                     # 业务逻辑
      → core/search/fetchers/local/arxiv.py           # 纯 I/O
```

### 2. 引入 fetchers 层分离 I/O

重构前的 `arxiv_search.py`（148 行被删减）：

```python
# 混合了 HTTP 请求、XML 解析、业务过滤
async def search_arxiv(query, max_results):
    url = f"http://export.arxiv.org/api/query?..."
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
    # ... 100+ 行解析和过滤逻辑
```

重构后拆分为两个文件：

```python
# fetchers/local/arxiv.py — 纯 I/O（129 行）
async def fetch_arxiv_papers(query, max_results) -> list[dict]:
    """获取原始数据，不含业务逻辑"""
    ...

# arxiv_search.py — 纯业务逻辑
async def search_arxiv(query, max_results):
    raw = await fetch_arxiv_papers(query, max_results)
    return [transform(item) for item in raw if meets_criteria(item)]
```

### 3. 引入 Repository 模式

```python
# repositories/source_document_repository.py
class SourceDocumentRepository:
    """数据访问层 — 13 个 CRUD 方法，所有 SQL 查询集中在这里"""

    async def find_by_source_and_id(self, source, source_id): ...
    async def upsert(self, document): ...
    async def find_duplicates(self, url_hash): ...
```

## 迁移步骤（实际执行顺序）

1. 先建 `core/` 目录，把 `search/`、`analysis/`、`lark/`、`processors/` 移入
2. 全量更新 import 路径（一次 commit，67 个文件改动）
3. 逐步引入 `features/` 模块，把 API handler 里的编排逻辑抽出来
4. 引入 `fetchers/` 层，从一个数据源开始（arxiv），验证模式后推广
5. 引入 `repositories/`，把散落在各处的数据库操作集中

> 关键经验：一次只做一种结构变更（移目录 / 抽层 / 改接口），不要混在一起。每次变更后跑测试确认没有 import 断裂。
