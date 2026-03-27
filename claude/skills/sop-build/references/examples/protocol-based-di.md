# 示例：Protocol-based DI — 消除存储模式分支

## 问题

服务需要支持两种运行模式：

- **开发模式**：内存存储，无需 Redis/MySQL，一条命令启动
- **生产模式**：Redis + MySQL，支持多副本

最初用 `if/else` 分支实现：

```python
# endpoints/tasks.py（到处都是这样的分支）
@router.post("/tasks")
async def create_task(request: CreateTaskRequest):
    if settings.USE_MEMORY_STORE:
        task = memory_store.create_task(request)
        memory_store.add_event(task.id, "created")
    else:
        async with get_db() as db:
            task = TaskRepository(db).create(request)
            await db.commit()
            EventRepository(db).add(task.id, "created")
            await db.commit()
    return task

# endpoints/conversations.py（同样的模式）
@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: str):
    if settings.USE_MEMORY_STORE:
        return memory_store.get_conversation(conv_id)
    else:
        async with get_db() as db:
            conv = ConversationRepository(db).get(conv_id)
            if not conv:
                raise HTTPException(404)
            return conv
```

**统计**：31 个 `if use_memory_store` 分支散落在端点文件中。

问题：

- 每个端点有两条代码路径，但只有一条在生产跑 → 另一条无人测试
- 改一个功能要改两处
- 代码膨胀，可读性差
- Bug 经常只在一个分支修复，另一个遗漏

## 重构方案

### 步骤 1：定义 Protocol 接口

```python
# services/protocols.py
from typing import Protocol, Optional

class TaskService(Protocol):
    async def create_task(self, request: CreateTaskRequest) -> Task: ...
    async def get_task(self, task_id: str) -> Optional[Task]: ...
    async def list_tasks(self, conv_id: str) -> list[Task]: ...
    async def update_status(self, task_id: str, status: str) -> None: ...

class ConversationService(Protocol):
    async def create(self, user_id: str, name: str) -> Conversation: ...
    async def get(self, conv_id: str) -> Optional[Conversation]: ...
    async def list_for_user(self, user_id: str) -> list[Conversation]: ...
    async def soft_delete(self, conv_id: str) -> None: ...

class EventPersistenceService(Protocol):
    async def persist(self, event: TaskEvent) -> None: ...
    async def get_events(self, task_id: str) -> list[TaskEvent]: ...

class TaskLifecycleService(Protocol):
    async def finalize(self, task_id: str, status: str) -> None: ...
```

### 步骤 2：MySQL 实现

```python
# services/mysql_task_service.py
class MysqlTaskService:
    def __init__(self, db_session_factory):
        self.db_session_factory = db_session_factory

    async def create_task(self, request: CreateTaskRequest) -> Task:
        async with self.db_session_factory() as db:
            task = TaskRepository(db).create(request)
            await db.commit()
            return task
```

### 步骤 3：Memory 实现

```python
# mocks/memory_task_service.py
class MemoryTaskService:
    def __init__(self):
        self._tasks: dict[str, Task] = {}

    async def create_task(self, request: CreateTaskRequest) -> Task:
        task = Task(id=generate_id(), **request.dict())
        self._tasks[task.id] = task
        return task
```

### 步骤 4：集中装配（Provider）

```python
# services/provider.py
from app.settings import settings

_task_service: Optional[TaskService] = None
_conversation_service: Optional[ConversationService] = None

def get_task_service() -> TaskService:
    global _task_service
    if _task_service is None:
        if settings.USE_MEMORY_STORE:
            from app.mocks.memory_task_service import MemoryTaskService
            _task_service = MemoryTaskService()
        else:
            from app.services.mysql_task_service import MysqlTaskService
            _task_service = MysqlTaskService(get_db_session)
    return _task_service
```

### 步骤 5：端点代码变成单路径

```python
# endpoints/tasks.py — 重构后
@router.post("/tasks")
async def create_task(
    request: CreateTaskRequest,
    task_svc: TaskService = Depends(get_task_service),
):
    task = await task_svc.create_task(request)
    return task

@router.get("/tasks/{task_id}")
async def get_task(
    task_id: str,
    task_svc: TaskService = Depends(get_task_service),
):
    task = await task_svc.get_task(task_id)
    if not task:
        raise HTTPException(404)
    return task
```

## 迁移数据

- **删除**：1224 行（31 个 if/else 分支 + memory_store 中的废弃方法）
- **新增**：1621 行（4 个 Protocol + 4 个 MySQL 实现 + 4 个 Memory 实现 + provider）
- 改动涉及 19 个文件

## 效果

- 端点代码从每个函数 20-40 行缩减到 5-10 行
- 零 `use_memory_store` 分支在业务代码中
- 所有模式切换集中在 `provider.py` 一个文件
- 测试可以独立验证每个 service 实现
- 新增功能只需实现一次接口

## 何时应该做这个重构

- 当 if/else 存储分支超过 5 处时
- 当 bug 经常"只在一个模式下修复"时
- 当新功能需要在两处都添加时
- 不要一开始就做——等分支数量积累到明显的维护痛点
