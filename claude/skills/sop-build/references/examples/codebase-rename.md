# 示例：全局命名重构 — Job → Task

## 问题

项目早期用"Job"表示用户发起的计算任务，后来发现：

- 领域模型中 "Task" 更准确（Job 暗示后台批处理，Task 暗示用户发起的操作）
- 前端已经开始混用 `activeJob` 和 `activeTask`
- Redis key 用 `myapp:job:*`，ORM 用 `jobs` 表，API 用 `/jobs`
- 排查问题时不知道 "job_xxx" 对应的是哪个 "task_xxx"

## 执行方案

### 需要同步改名的层

| 层 | 旧命名 | 新命名 |
|---|--------|--------|
| ORM model | `Job`, `JobEvent` | `Task`, `TaskEvent` |
| DB table | `jobs`, `job_events` | `tasks`, `task_events` |
| Alembic migration | `op.rename_table()` | — |
| API endpoint | `/api/v1/jobs` | `/api/v1/tasks` |
| Redis key | `myapp:job:{id}` | `myapp:task:{id}` |
| Redis service | `JobStateService` | `TaskStateService` |
| Repository | `JobRepository` | `TaskRepository` |
| Frontend type | `Job`, `activeJob` | `Task`, `activeTask` |
| Frontend hook | `useFoldingJob` | `useFoldingTask` |
| ID generator | `job_` prefix | `task_` prefix |
| 测试文件 | `test_job_*.py` | `test_task_*.py` |

### 实际改动统计

```text
46 files changed, 2580 insertions(+), 2500 deletions(+)
```

### 执行步骤

1. **先改 ORM + DB migration**

```python
# Alembic migration
def upgrade():
    op.rename_table("jobs", "tasks")
    op.rename_table("job_events", "task_events")
    # 更新外键
    op.alter_column("task_events", "job_id", new_column_name="task_id")
```

1. **改 Repository 层**

```python
# 旧文件 repositories/job.py → 新文件 repositories/task.py
class TaskRepository:  # 原 JobRepository
    ...
```

1. **改 Service 层**

```python
# 旧文件 services/job_state.py → 保留为 re-export shim
from app.services.task_state import TaskStateService
# 一个版本后删除这个 shim

# 新文件 services/task_state.py
class TaskStateService:  # 原 JobStateService
    KEY_PREFIX = "myapp:task"  # 原 "myapp:job"
```

1. **改 API 端点**

```python
# 旧路径 endpoints/jobs.py → 新路径 endpoints/tasks.py
router = APIRouter(prefix="/tasks")  # 原 "/jobs"
```

1. **改前端 type 和 hook**

```typescript
// 旧
interface Job { ... }
const { activeJob } = useFoldingJob();

// 新
interface Task { ... }
const { activeTask } = useFoldingTask();
```

1. **改 ID 生成器**

```python
# 旧
def generate_job_id() -> str:
    return f"job_{ulid.new()}"

# 新
def generate_task_id() -> str:
    return f"task_{ulid.new()}"
```

1. **改所有测试文件**

### 过渡兼容

对于已有生产数据的 Redis key，在服务层做兼容读取：

```python
async def get_task(self, task_id: str) -> Optional[dict]:
    # 先查新 key
    data = self.redis.get(f"myapp:task:{task_id}")
    if not data:
        # 兼容旧 key（一个版本后删除）
        data = self.redis.get(f"myapp:job:{task_id}")
    return json.loads(data) if data else None
```

## 其他实际发生过的重命名

实际项目中发生过的全局重命名：

| 时间 | 旧名 | 新名 | 原因 |
|------|------|------|------|
| 早期 | `Project` | `Folder` | 语义不匹配 |
| 中期 | `Job` | `Task` | 领域术语统一 |
| 中期 | `StructureArtifact` | `Structure` | 过度命名 |
| 后期 | `retry` | `regenerate` | 用户理解的术语 |
| 后期 | `Folder` | 合并到 `Conversation` | 简化数据模型 |
| 多次 | 外部代理服务名 | 新名字 | 第三方改名，连锁影响 |

## 关键经验

1. **一次改完所有层** — 不要分几个 PR 改，留一半旧名字比全是旧名字更混乱
2. **保留旧文件作为 re-export shim** — 外部依赖有缓冲期
3. **ID 前缀也要改** — 不然日志里 `job_xxx` 和 `task_xxx` 混在一起
4. **加 migration** — 生产数据的表名和列名不能靠代码改
5. **Redis key 做兼容读** — 旧数据在 TTL 内仍需可读
6. **不要频繁改名** — 每次全局重命名是 2500+ 行改动，确认后再执行
