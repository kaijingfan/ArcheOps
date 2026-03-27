# 示例：用户资源隔离 — 从零散检查到统一所有权校验

## 问题

项目初期大部分端点没有认证，或者认证是可选的：

```python
# 重构前：有些端点有认证，有些没有
@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: str):
    # 没有认证！任何人都能访问任何对话
    conv = await repo.get(conv_id)
    return conv

@router.post("/tasks")
async def create_task(request: CreateTaskRequest):
    # 有认证但没有所有权检查
    user = get_current_user(request)  # 知道是谁
    task = await repo.create(request)  # 但没验证 conversation 是不是他的
    return task
```

后果：

- 用户 A 可以查看用户 B 的对话和任务
- 用户 A 可以在用户 B 的对话中创建任务
- 用户 A 可以下载用户 B 的计算结果

## 修复方案

### 步骤 1：创建共享所有权校验模块

```python
# api/v1/deps.py
from fastapi import Depends, HTTPException

async def get_user_project(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Project:
    """获取当前用户的 project（MVP 每用户一个 project）"""
    project = await ProjectRepository(db).get_by_user(current_user.id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project

async def verify_conversation_ownership(
    conv_id: str,
    project: Project = Depends(get_user_project),
    db: AsyncSession = Depends(get_db),
) -> Conversation:
    """验证对话属于当前用户"""
    conv = await ConversationRepository(db).get(conv_id)
    if not conv or conv.project_id != project.id:
        raise HTTPException(404, "Conversation not found")
    return conv

async def verify_task_ownership(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Task:
    """验证任务属于当前用户"""
    task = await TaskRepository(db).get(task_id)
    if not task or task.user_id != current_user.id:
        raise HTTPException(404, "Task not found")
    return task
```

### 步骤 2：所有端点使用 Depends 注入

```python
# endpoints/conversations.py
@router.get("/conversations/{conv_id}")
async def get_conversation(
    conv: Conversation = Depends(verify_conversation_ownership),
):
    return conv  # 走到这里说明所有权已验证

@router.delete("/conversations/{conv_id}")
async def delete_conversation(
    conv: Conversation = Depends(verify_conversation_ownership),
    conv_svc: ConversationService = Depends(get_conversation_service),
):
    await conv_svc.soft_delete(conv.id)

# endpoints/tasks.py
@router.post("/tasks")
async def create_task(
    request: CreateTaskRequest,
    conv: Conversation = Depends(verify_conversation_ownership),
    current_user: User = Depends(get_current_user),
):
    # conv 已验证属于当前用户
    task = await task_svc.create(request, conv.id, current_user.id)
    return task

@router.get("/tasks/{task_id}/stream")
async def stream_task(
    task: Task = Depends(verify_task_ownership),
):
    return EventSourceResponse(generate_events(task))
```

### 步骤 3：资源所有权链

```text
User
 └── Project (1:1 in MVP)
      └── Conversation (1:N)
           └── Task (1:N)
                └── TaskEvent (1:N)
                └── Structure (1:N)
```

校验路径：

- 访问 Conversation → 检查 `conv.project.user_id == current_user.id`
- 访问 Task → 检查 `task.user_id == current_user.id`
- 访问 Structure → 先验证 task 所有权
- 下载文件 → 先验证 task 所有权

### 步骤 4：迁移中删除越权 API

```python
# 删除：跨用户查询端点
# @router.get("/users/{user_id}")  # 不需要查看其他用户
```

## 改动统计

```text
14 files changed, 558 insertions(+), 711 deletions(-)
```

代码反而减少了 —— 因为统一的 Depends 替代了分散的手动检查。

## 效果

- 所有端点都要求认证
- 用户只能访问自己的资源
- 所有权校验逻辑集中在 `deps.py`，不分散在各端点
- 新增端点用 `Depends(verify_xxx_ownership)` 就自动有隔离

## 原则

1. **从第一天就做隔离** — 后补比前置难 10 倍，因为已有的测试都不带认证
2. **返回 404 而非 403** — 不暴露资源存在性
3. **用 Depends 注入而非手写** — 自动应用，不会遗漏
4. **所有权链式校验** — 只需要验证链的起点（project → user），子资源沿链检查
