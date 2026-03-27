# 示例：优雅关闭 — 防止任务卡在 processing 状态

## 问题

K8s 滚动更新或 Pod 重启时，正在处理的异步任务被强行终止：

```text
1. 用户提交搜索任务 → task_manager 标记为 "processing"
2. Pod 收到 SIGTERM → 直接退出
3. 任务永远停在 "processing" 状态
4. 前端一直转圈，用户只能手动刷新
```

## 修复

### 步骤 1：注册 SIGTERM Handler

```python
# main.py
import signal
import asyncio

async def cleanup_processing_tasks():
    """清理所有进行中的任务，标记为失败"""
    try:
        from app.features.multi_source_search.task_manager import task_manager
        count = task_manager.mark_processing_tasks_as_failed(
            reason="pod_restart"
        )
        logger.info(f"已标记 {count} 个任务为失败状态")
    except Exception as e:
        logger.error(f"清理任务失败: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ... 启动逻辑 ...

    # 注册优雅关闭
    loop = asyncio.get_event_loop()
    signal.signal(
        signal.SIGTERM,
        lambda *_: loop.create_task(cleanup_processing_tasks())
    )

    yield

    # 关闭时也执行清理
    await cleanup_processing_tasks()
    stop_workers()
```

### 步骤 2：Task Manager 添加清理方法

```python
# features/multi_source_search/task_manager.py

class RedisTaskManager:
    def mark_processing_tasks_as_failed(self, reason: str = "unknown") -> int:
        """将所有 processing 状态的任务标记为 failed"""
        count = 0
        # 扫描所有任务 key
        for key in self.redis.scan_iter(f"{self.prefix}:*"):
            task = json.loads(self.redis.get(key))
            if task.get("status") == "processing":
                task["status"] = "failed"
                task["error"] = f"Task interrupted: {reason}"
                task["failed_at"] = datetime.now().isoformat()
                self.redis.setex(key, self.ttl, json.dumps(task))
                count += 1
        return count
```

### 步骤 3：K8s 给足关闭时间

```yaml
# backend-deployment.yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 30  # 给 30 秒做清理
      containers:
        - name: backend
          # ...
```

## 关闭流程

```text
SIGTERM 收到
  ├── 停止接受新请求
  ├── 等待进行中的请求完成（最多 30 秒）
  ├── 标记未完成的异步任务为 failed
  ├── 关闭数据库连接池
  ├── 停止 worker 线程
  └── 进程退出
```

## 效果

- Pod 重启后，前端看到任务失败而非永远转圈
- 用户可以重新提交任务
- 无数据丢失（任务状态正确记录）

## 注意

这是临时方案。更完善的方案是：

- 任务心跳机制（processing 状态的任务定期更新心跳，超时自动标记失败）
- 使用 Celery/RQ 等专业任务队列
- 但对于小团队，SIGTERM handler + 清理方法已经够用
