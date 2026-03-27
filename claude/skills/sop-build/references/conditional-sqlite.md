# Conditional: SQLite 线上使用

> 触发条件：服务使用 SQLite 作为线上数据存储（非仅测试/开发用途）。

---

## 适用 vs 不适用

| 适用场景 | 不适用场景 |
|----------|-----------|
| 离线构建、在线只读查询 | 高频在线写入（用户数据、订单） |
| 数据量 < 数十 GB | 需要跨实例写一致性 |
| 嵌入式元数据存储（索引映射、配置） | 需要在线 schema 迁移 |
| 多实例只读共享（挂载同一文件） | 需要行级锁 / 事务隔离 |
| 缓存层（可丢失、可重建） | 数据丢失不可恢复 |

**典型合理场景**：AI/Science 服务中，离线脚本构建 `.db` 文件 → 多 Pod 只读挂载 → 在线查询。

---

## 审计清单

### 读写模式

- [ ] SQLite 文件在线上是否**只读**？如果是，可安全用于多实例部署。
- [ ] 如果有写操作，是否仅限于单进程离线脚本（非在线请求路径）？
- [ ] 写操作是否使用 WAL 模式（`PRAGMA journal_mode=WAL`）？
- [ ] 是否设置了 `busy_timeout`（防止锁等待无限阻塞）？

### 多实例安全

- [ ] 多 Pod 访问同一个 SQLite 文件时，是否全部以**只读**方式挂载？
- [ ] 只读连接是否使用 URI 模式？（`sqlite3.connect("file:path?mode=ro", uri=True)`）
- [ ] 是否有多个进程/Pod 同时**写**同一个 SQLite 文件？如果有，这是一个 P0 问题。
- [ ] 共享文件系统（NAS / vePFS）上的 SQLite 是否避免了 WAL 模式？（网络文件系统上 WAL 可能不可靠）

### 数据生命周期

- [ ] 数据更新方式是否为**全量替换**（新 `.db` 文件替换旧文件），而非在线 migration？
- [ ] 替换流程是否原子？（先写临时文件 → rename，避免读到半成品）
- [ ] 数据源是否可重建？（有构建脚本，丢失后可重新生成）
- [ ] 是否有数据版本标识？（文件名、metadata 表、或外部记录）

### 性能

- [ ] 查询路径是否有合适的索引？（`EXPLAIN QUERY PLAN` 确认无全表扫描）
- [ ] 是否避免了 N+1 查询模式？
- [ ] 大结果集是否分页或限制返回量？
- [ ] 连接是否短生命周期？（用完即关，避免文件句柄泄漏）

---

## 关键配置

```python
import sqlite3

# 只读连接（推荐用于线上服务）
conn = sqlite3.connect("file:/data/db/literature.db?mode=ro", uri=True, timeout=2)

# 如果必须写（离线脚本场景）
conn = sqlite3.connect("/data/db/literature.db", timeout=10)
conn.execute("PRAGMA journal_mode=WAL")      # 允许读写并发
conn.execute("PRAGMA busy_timeout=5000")      # 锁等待 5 秒
conn.execute("PRAGMA synchronous=NORMAL")     # WAL 模式下安全且更快
```

---

## 常见架构模式

### SQLite + FAISS（AI/Science 服务）

```text
离线构建:
  raw data → 构建脚本 → literature.db (元数据)
                       → vector_index/ (FAISS 向量)
                       → models/ (嵌入模型)

在线查询:
  query → FTS5 全文搜索 (SQLite)
        → FAISS 向量检索
        → RRF 融合排序
        → SQLite 补全元数据 → 返回结果
```

SQLite 存元数据（标题、摘要、ID 映射），FAISS 存向量。两者都是只读文件，通过共享文件系统挂载到多个 Pod。

### SQLite 作为缓存层

```python
# 适用于：计算结果缓存、可丢失数据
# 必须：WAL 模式 + busy_timeout
# 隔离：每个实例独立的 cache.db（不共享写）
```

---

## 何时迁移到 PostgreSQL/MySQL

出现以下任一情况时，应考虑迁移：

1. **需要在线写入** — 用户数据、标注、收藏等来自请求路径的写操作
2. **需要跨实例写一致性** — 多个 Pod 写同一份数据
3. **需要在线 schema 迁移** — Alembic/Flyway 等工具管理 schema 演进
4. **数据量超过单机内存** — SQLite 性能依赖文件系统缓存
5. **需要行级锁** — 并发事务隔离需求

---

## 参考项目

| 项目 | SQLite 用法 | 关键模式 |
|------|-------------|---------|
| Arcanine | 文献元数据 + FTS5 全文索引 | 离线构建、多 Pod 只读挂载、URI `?mode=ro` |
