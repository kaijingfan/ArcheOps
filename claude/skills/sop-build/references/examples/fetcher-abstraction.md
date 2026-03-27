# 示例：外部依赖抽象 — Fetcher 层设计

## 问题

每个数据源的搜索模块直接内嵌 HTTP 请求和数据解析：

```python
# 重构前：arxiv_search.py（148 行混合逻辑）
async def search_arxiv(query, max_results):
    # HTTP 请求（I/O）
    url = f"http://export.arxiv.org/api/query?search_query={query}"
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(url)

    # XML 解析（I/O 后处理）
    root = ET.fromstring(response.text)
    entries = root.findall("{http://www.w3.org/2005/Atom}entry")

    # 业务逻辑（过滤、评分、格式化）
    results = []
    for entry in entries:
        paper = parse_entry(entry)
        if meets_criteria(paper):
            paper["score"] = calculate_relevance(paper, query)
            results.append(paper)

    return sorted(results, key=lambda x: x["score"], reverse=True)
```

问题：

- 无法独立测试业务逻辑（必须 mock HTTP）
- 换数据源代理（直连 → 海外代理）要改业务代码
- 6 个数据源 × 2 种访问方式 = 12 种组合，散落各处
- 代理不可用时无 fallback

## 重构方案

### 引入 Fetchers 层

```text
core/search/
├── fetchers/                   # 新增：I/O 抽象层
│   ├── __init__.py             # 公共接口
│   ├── local/                  # 直连实现
│   │   ├── __init__.py
│   │   ├── arxiv.py            # arxiv 直连获取
│   │   ├── wechat.py
│   │   └── hackernews.py
│   └── proxy/                  # 代理实现
│       ├── __init__.py
│       ├── client.py           # 统一代理客户端
│       ├── arxiv.py            # arxiv 走代理获取
│       └── hackernews.py
├── arxiv_search.py             # 业务逻辑（不含 I/O）
├── wechat/
│   ├── wechat_search.py
│   └── wechat_crawler.py
└── hackernews_search.py
```

### Fetcher 接口约定

```python
# fetchers/local/arxiv.py — 纯 I/O
async def fetch_arxiv_papers(query: str, max_results: int) -> list[dict]:
    """
    获取 arxiv 原始数据。
    返回标准化的 dict 列表，不含业务逻辑。
    """
    url = f"http://export.arxiv.org/api/query?search_query={query}"
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(url)
    return parse_arxiv_xml(response.text)


# fetchers/proxy/arxiv.py — 走代理的相同接口
async def fetch_arxiv_papers(query: str, max_results: int) -> list[dict]:
    """通过海外代理获取 arxiv 数据（相同接口，不同实现）"""
    client = ProxyClient(base_url=app_settings.PROXY_BASE_URL)
    response = await client.get(f"/proxy/arxiv?query={query}")
    return response.json()
```

### 业务逻辑层（不含 I/O）

```python
# arxiv_search.py — 重构后
from app.config.settings import app_settings

async def search_arxiv(query: str, max_results: int) -> list[dict]:
    """
    搜索 arxiv 论文。
    业务逻辑（过滤、评分、排序），不直接做 HTTP 请求。
    """
    # 根据配置选择 fetcher
    if app_settings.PROXY_ENABLED:
        from app.core.search.fetchers.proxy.arxiv import fetch_arxiv_papers
    else:
        from app.core.search.fetchers.local.arxiv import fetch_arxiv_papers

    try:
        raw_papers = await fetch_arxiv_papers(query, max_results)
    except Exception:
        # fallback：代理失败时尝试直连
        if app_settings.PROXY_ENABLED:
            from app.core.search.fetchers.local.arxiv import fetch_arxiv_papers as local_fetch
            raw_papers = await local_fetch(query, max_results)
        else:
            raise

    # 纯业务逻辑
    return [
        {**paper, "score": calculate_relevance(paper, query)}
        for paper in raw_papers
        if meets_criteria(paper)
    ]
```

### 统一代理客户端

```python
# fetchers/proxy/client.py
class ProxyClient:
    """统一的代理客户端，所有走代理的 fetcher 共用"""

    def __init__(self):
        self.base_url = app_settings.PROXY_BASE_URL
        self.api_key = app_settings.PROXY_API_KEY
        self.timeout = httpx.Timeout(60.0)  # 代理链路更长，timeout 更大

    async def get(self, path: str, params: dict = None) -> httpx.Response:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await client.get(
                f"{self.base_url}{path}",
                params=params,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
```

## 测试策略

```python
# tests/unit/core/search/test_arxiv_search.py

# 用 fixture 数据测试业务逻辑，不需要网络
MOCK_ARXIV_DATA = [
    {"title": "Paper A", "abstract": "relevant content", "published": "2025-01-01"},
    {"title": "Paper B", "abstract": "irrelevant", "published": "2025-01-02"},
]

async def test_search_filters_irrelevant(monkeypatch):
    """测试业务逻辑：不相关的论文被过滤"""
    monkeypatch.setattr(
        "app.core.search.fetchers.local.arxiv.fetch_arxiv_papers",
        AsyncMock(return_value=MOCK_ARXIV_DATA),
    )
    results = await search_arxiv("relevant topic", max_results=10)
    assert len(results) == 1
    assert results[0]["title"] == "Paper A"
```

## 迁移步骤

1. 创建 `fetchers/local/` 目录，把第一个数据源的 I/O 代码提取出来
2. 验证重构后的搜索功能等价（对比测试）
3. 逐步迁移其他数据源
4. 引入 `fetchers/proxy/` 实现代理版本
5. 在业务层添加 fallback 逻辑

## 关键经验

- **从一个数据源开始**，验证模式可行后再推广
- **Fetcher 只做 I/O**，返回标准化的 dict/list，不含业务判断
- **Fallback 写在业务层**，不是 fetcher 内部
- **代理服务名字会变**（项目中从 Bifrost → Queqiao → Hoopa 改了三次），抽象层让改名只需改一处
