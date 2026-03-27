# 示例：存储架构演进 — 从全量入库到混合存储

## 问题

数据爬取类服务把所有数据存进 MySQL：

```sql
-- 每个数据源一张表，content 是 TEXT 类型
CREATE TABLE wechat_articles (
    id INT PRIMARY KEY,
    title VARCHAR(255),
    content TEXT,          -- 全文内容，几 KB 到几十 KB
    raw_html LONGTEXT,     -- 原始 HTML，更大
    created_at DATETIME
);

-- 类似的还有 twitter_posts, linkedin_posts, arxiv_papers...
-- 8 个数据源 × 每日数百条 = 数据库快速膨胀
```

结果：

- MySQL 数据库从 300MB 膨胀到 6GB
- 查询变慢，备份时间长
- `content` 和 `raw_html` 列只在生成报告时读一次，但占了 95% 的空间

## 重构方案

### 阶段 1：基础设施（FileStorage 类）

```python
# utils/file_storage.py
class FileStorage:
    """统一的文件系统操作接口"""

    def __init__(self, base_path: str):
        self.base_path = Path(base_path)

    def save_task_raw(self, task_id: str, source: str, data: dict):
        """保存任务原始数据"""
        path = self.base_path / "tasks" / task_id / "raw" / source / "results.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))

    def save_report(self, report_id: str, content: str):
        """保存报告内容"""
        path = self.base_path / "reports" / report_id / "report.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def load_report(self, report_id: str) -> Optional[str]:
        path = self.base_path / "reports" / report_id / "report.md"
        return path.read_text() if path.exists() else None
```

### 阶段 2：统一文档表（替代 8 张源表）

```python
# models/source_document.py
class SourceDocument(Base):
    """统一的文档元数据表 — 替代 8 张数据源表"""
    __tablename__ = "source_documents"

    id = Column(Integer, primary_key=True)
    source = Column(String(50), index=True)        # "arxiv", "wechat", ...
    source_id = Column(String(255), index=True)     # 源端唯一 ID
    url = Column(String(1024))
    title = Column(String(500))
    summary = Column(Text)                          # 摘要（短文本，留在 DB）
    file_path = Column(String(500))                 # 全文内容的文件路径
    # 不再存 content 和 raw_html
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
```

### 阶段 3：数据库只存元数据和状态

```text
# 最终的数据流
搜索 → 原始结果存文件系统 tasks/{task_id}/raw/
     → 元数据存 search_tasks 表
     → 分析结果存文件系统 tasks/{task_id}/processed/
     → 报告存文件系统 reports/{report_id}/
     → 报告元数据存 reports 表
```

### 阶段 4：Task-centric 目录结构

```text
outputs/
├── tasks/
│   └── search_20250301_143022_abc12/
│       ├── raw/
│       │   ├── arxiv/results.json
│       │   ├── wechat/results.json
│       │   └── hackernews/results.json
│       ├── processed/
│       │   └── analyzed_items.json
│       ├── intermediate/
│       │   └── source_markdown/        # 中间 Markdown
│       └── logs/
│           └── pipeline.jsonl
├── reports/
│   └── rpt_20250301_150000_def45/
│       ├── report.md
│       └── metadata.json
├── assets/
│   └── images/                         # 共享图片资源
└── global/
    ├── linkedin_snapshots/             # 调试快照
    └── wechat_debug/                   # 转换失败记录
```

## 迁移策略（实际执行顺序）

1. **双写阶段**：新数据同时写旧表和新表/文件系统，验证一致性
2. **历史迁移**：跑迁移脚本把旧数据搬到文件系统
3. **读切换**：API 从新路径读取，旧路径做 fallback
4. **旧表清理**：确认无依赖后 drop 旧表

```python
# services/source_document_service.py — 双写示例
class SourceDocumentService:
    async def save(self, document):
        # 写新表
        await self.repository.upsert(document)
        # 写文件系统
        self.file_storage.save_task_raw(
            task_id=document.task_id,
            source=document.source,
            data=document.to_dict()
        )
        # 写旧表（兼容期）
        await self.legacy_db.save(document)
```

## 效果

- 数据库大小：6GB → 300MB（减少 95%）
- 查询速度显著提升
- 备份从分钟级降到秒级
- 清理过期数据只需 `rm -rf tasks/{old_task_id}`

## 关键教训

- **不要等数据库爆了才做**——如果你的服务会持续产生大文本数据，从第一天就用混合存储
- **双写是安全的迁移策略**——先并行运行，验证一致性后再切
- **Task-centric 目录比 source-centric 好**——按任务组织，生命周期管理更简单
