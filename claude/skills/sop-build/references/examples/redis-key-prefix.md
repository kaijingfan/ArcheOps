# 示例：Redis Key 管理 — 从 multi-DB 到单 DB + Key Prefix

## 问题

最初的 Redis 使用方式：不同业务用不同的 DB index 隔离。

```python
# 重构前：redis_db.py
class RedisDB(IntEnum):
    TASK_STATUS = 1       # 任务状态
    SESSION_STORE = 2     # 用户会话
    RATE_LIMITER = 3      # 限流
    VERIFICATION_CODE = 4 # 验证码
    LLM_CACHE = 5         # LLM 缓存

# 使用时
redis_client = redis.Redis(host=host, port=port, db=RedisDB.TASK_STATUS.value)
```

问题：

- **Redis Cluster 不支持多 DB**（只有 db=0）——迁移到集群就挂
- 无法跨 DB 执行 `MULTI/EXEC` 事务
- 操作需要 `SELECT` 切换 DB，增加复杂性
- 监控困难，Key 分散在多个 DB

## 重构方案

### Key Prefix Enum

```python
# db/redis_db.py
from enum import Enum

class RedisKeyPrefix(str, Enum):
    """
    Redis Key 前缀枚举。
    用于业务隔离，替代多 DB 方案。
    """
    # === 验证服务 ===
    VERIFICATION_CODE = "myapp:verification:code"
    VERIFICATION_RATE = "myapp:verification:rate"
    VERIFICATION_IP = "myapp:verification:ip"

    # === 任务管理 ===
    TASK_STATUS = "myapp:multi_source_search:task"

    # === 会话缓存 ===
    SESSION_USER = "myapp:session:user"

    # === 限流 ===
    RATE_LIMIT = "myapp:ratelimit"

    # === LLM 缓存 ===
    LLM_CACHE = "myapp:cache:llm"
```

### 统一 Redis 客户端

```python
# utils/redis_cache.py
class RedisCache:
    def __init__(self, key_prefix: RedisKeyPrefix):
        self.prefix = key_prefix.value

    def _make_key(self, key: str) -> str:
        return f"{self.prefix}:{key}"

    def get(self, key: str) -> Optional[str]:
        return self._client.get(self._make_key(key))

    def set(self, key: str, value: str, ttl: int = 300):
        self._client.setex(self._make_key(key), ttl, value)

    def delete(self, key: str):
        self._client.delete(self._make_key(key))
```

### 环境隔离

```yaml
# K8s ConfigMap
# 本地测试
REDIS_DB: "10"

# 生产环境
REDIS_DB: "0"
```

不同环境用不同 DB index（不是不同 key prefix），这样同一个 Redis 实例可以服务多个环境而互不干扰。

## Key 命名规范

```text
{app}:{business_domain}:{resource}:{identifier}

示例：
myapp:verification:code:user@example.com      # 验证码
myapp:verification:rate:user@example.com       # 邮箱发送频率
myapp:verification:ip:192.168.1.1              # IP 频率限制
myapp:multi_source_search:task:search_20250301  # 任务状态
myapp:session:user:12345                        # 用户会话
```

## 迁移步骤

1. 创建 `RedisKeyPrefix` enum
2. 创建 `RedisCache` 工具类，接受 prefix 参数
3. 逐个服务迁移：验证码 → 会话 → 任务状态 → 事件去重
4. 保留旧的 `RedisDB` 类做向后兼容（标记 deprecated）
5. 更新 K8s ConfigMap 添加 `REDIS_DB` 配置

## 效果

- Redis Cluster 兼容
- 所有 Key 可通过 `KEYS myapp:*` 一次查看
- 监控只需关注一个 DB
- 新业务加一行 enum 就能使用
