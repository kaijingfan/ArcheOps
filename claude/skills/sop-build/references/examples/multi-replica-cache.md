# 示例：多副本缓存问题 — 从 SimpleCache 到 Redis

## 问题

服务使用进程内缓存存储用户会话和验证码：

```python
# 重构前：auth_service.py
from cachetools import TTLCache

_user_cache = TTLCache(maxsize=100, ttl=300)  # 5分钟过期

async def get_current_user(token: str) -> User:
    if token in _user_cache:
        return _user_cache[token]
    user = await db.query(User).filter_by(token=token).first()
    _user_cache[token] = user
    return user
```

单副本运行没问题。部署到 K8s 后 `replicas: 2`：

- 用户请求被 Service 负载均衡到不同 Pod
- Pod A 缓存了用户，Pod B 没有 → 命中率从 ~100% 降到 ~50%
- 验证码发到 Pod A，验证请求打到 Pod B → 验证永远失败

## 修复

### 步骤 1：创建 Redis 缓存工具类

```python
# utils/redis_cache.py
class RedisCache:
    """分布式缓存，替代进程内 TTLCache"""

    def __init__(self, key_prefix: RedisKeyPrefix):
        self.prefix = key_prefix
        self._client = None  # lazy init

    def _get_client(self):
        if self._client is None:
            self._client = redis.Redis(
                host=app_settings.REDIS_HOST,
                port=app_settings.REDIS_PORT,
                db=app_settings.REDIS_DB,
            )
        return self._client

    def get(self, key: str) -> Optional[str]:
        return self._get_client().get(f"{self.prefix}:{key}")

    def set(self, key: str, value: str, ttl: int = 300):
        self._get_client().setex(f"{self.prefix}:{key}", ttl, value)
```

### 步骤 2：迁移 auth_service

```python
# 重构后：auth_service.py
from app.utils.redis_cache import RedisCache
from app.db.redis_db import RedisKeyPrefix

_session_cache = RedisCache(key_prefix=RedisKeyPrefix.SESSION_USER)

async def get_current_user(token: str) -> User:
    cached = _session_cache.get(token)
    if cached:
        return User.from_json(cached)
    user = await db.query(User).filter_by(token=token).first()
    _session_cache.set(token, user.to_json(), ttl=300)
    return user
```

### 步骤 3：迁移验证码服务（工厂模式）

```python
# services/verification_service.py

class MemoryVerificationService:
    """开发环境用，单副本"""
    ...

class RedisVerificationService:
    """生产环境用，支持多副本"""
    def __init__(self):
        self.cache = RedisCache(key_prefix=RedisKeyPrefix.VERIFICATION_CODE)

    async def store_code(self, email: str, code: str):
        self.cache.set(email, code, ttl=300)  # 5分钟过期

    async def verify_code(self, email: str, code: str) -> bool:
        stored = self.cache.get(email)
        return stored == code

def create_verification_service():
    """工厂方法：根据环境自动选择实现"""
    if app_settings.REDIS_HOST:
        return RedisVerificationService()
    return MemoryVerificationService()
```

## 效果

- 缓存命中率：~50% → ~95%
- 验证码验证：间歇性失败 → 100% 可靠
- 无需改 API 接口，只改了存储后端

## 适用场景

任何进程内状态都应检查是否需要迁移到 Redis：

- 用户会话缓存
- 验证码 / OTP
- 任务状态
- 限流计数器
- 事件去重记录
