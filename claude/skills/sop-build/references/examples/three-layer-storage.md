# 示例：三层存储一致性 — Memory / Redis / MySQL

## 场景

全栈服务需要在三个存储层之间保持数据一致：

| 层 | 用途 | 特点 |
|---|------|------|
| Memory | 开发模式快速启动 | 重启丢失，单副本 |
| Redis | 热数据缓存、任务状态 | 快速、TTL、多副本共享 |
| MySQL | 持久化、查询 | 慢但可靠、事务安全 |

## 问题

三层存储不一致导致的 bug：

1. **Redis 有但 MySQL 没有**：任务状态写入 Redis 后 MySQL 写入失败，重启后任务丢失
2. **MySQL 有但 Redis 没有**：Redis 重启后缓存冷，API 认为任务不存在
3. **文件存在但 DB 无引用**：结构文件上传成功但 DB 记录创建失败，成为孤儿文件

## 方案

### DataConsistencyService

```python
# services/data_consistency.py
class DataConsistencyService:
    """三层存储一致性协调器"""

    def __init__(self, db, redis, filesystem):
        self.db = db
        self.redis = redis
        self.fs = filesystem

    async def create_task_consistent(self, task: Task) -> Task:
        """MySQL 是 source of truth，Redis 做读缓存"""
        # 1. 先写 MySQL（source of truth）
        async with self.db.begin() as txn:
            db_task = await TaskRepository(self.db).create(task)
            await txn.commit()

        # 2. 再写 Redis（缓存，失败不阻塞）
        try:
            await self.redis.set_task(db_task.id, db_task.to_dict())
        except RedisError:
            logger.warning(f"Redis write failed for task {db_task.id}, will be lazy-loaded")

        return db_task

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Redis 优先，MySQL fallback"""
        # 1. 先查 Redis
        cached = await self.redis.get_task(task_id)
        if cached:
            return Task.from_dict(cached)

        # 2. Redis miss，查 MySQL
        db_task = await TaskRepository(self.db).get(task_id)
        if db_task:
            # 回填 Redis
            try:
                await self.redis.set_task(task_id, db_task.to_dict())
            except RedisError:
                pass
            return db_task

        return None
```

### Session 持久化与恢复

外部计算服务的 session 映射需要跨重启持久化：

```python
# components/nanocc/session_manager.py
@dataclass
class ConvSessionRecord:
    session_id: str
    session_dir: str
    nanocc_url: str
    created_at: datetime

class ComputeSessionManager:
    """统一 session 元数据管理：Redis 主 + MySQL 备"""

    async def save_session(self, conv_id: str, record: ConvSessionRecord):
        """双写：Redis + MySQL"""
        # Redis（快速读取）
        await self.redis.hset(
            f"myapp:session:{conv_id}",
            mapping=record.to_dict(),
        )
        # MySQL（持久化）
        await self.db.execute(
            update(Conversation)
            .where(Conversation.id == conv_id)
            .values(nanocc_session=record.to_json())
        )

    async def get_session(self, conv_id: str) -> Optional[ConvSessionRecord]:
        """Redis 优先，MySQL fallback + 回填"""
        # 1. 查 Redis
        data = await self.redis.hgetall(f"myapp:session:{conv_id}")
        if data:
            return ConvSessionRecord.from_dict(data)

        # 2. MySQL fallback（Redis 重启后）
        conv = await self.db.get(Conversation, conv_id)
        if conv and conv.nanocc_session:
            record = ConvSessionRecord.from_json(conv.nanocc_session)
            # 回填 Redis
            await self.redis.hset(
                f"myapp:session:{conv_id}",
                mapping=record.to_dict(),
            )
            logger.info(f"Backfilled session {record.session_id} from MySQL to Redis")
            return record

        return None
```

### 文件-数据库关联的事务保证

```python
async def save_structure(self, task_id: str, filename: str, content: bytes):
    """先写文件，后建 DB 记录，失败回滚文件"""
    file_path = self.fs.save_structure(task_id, filename, content)
    try:
        async with self.db.begin() as txn:
            await StructureRepository(self.db).create(
                task_id=task_id,
                filename=filename,
                file_path=str(file_path),
            )
            await txn.commit()
    except Exception:
        # DB 失败，清理已写入的文件
        file_path.unlink(missing_ok=True)
        raise

async def cleanup_orphan_files(self):
    """定期清理无 DB 记录的孤儿文件"""
    all_files = self.fs.list_structure_files()
    db_paths = set(await StructureRepository(self.db).get_all_paths())
    orphans = [f for f in all_files if str(f) not in db_paths]
    for f in orphans:
        f.unlink()
        logger.info(f"Cleaned orphan file: {f}")
```

## 存储层职责划分原则

```text
写入路径：MySQL first → Redis cache → FileSystem
读取路径：Redis first → MySQL fallback → 回填 Redis
文件路径：FileSystem first → DB 记录 → 失败回滚文件
```

| 数据类型 | Source of Truth | 缓存层 |
|---------|-----------------|--------|
| 用户、对话 | MySQL | Redis (lazy) |
| 任务状态 | MySQL | Redis (write-through) |
| 实时事件 | Redis | MySQL (async persist) |
| 文件内容 | FileSystem | — |
| 文件引用 | MySQL | — |
| Session 映射 | MySQL | Redis (write-through) |

## 效果

- Redis 重启后服务自动恢复（MySQL fallback + 回填）
- MySQL 写入失败时 Redis 作为读缓存仍可用
- 孤儿文件定期清理
- 开发模式用 Memory 实现，无需 Redis/MySQL
