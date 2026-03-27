# 示例：配置管理 — 从硬编码到类型安全的集中配置

## 问题

> 说明：下面代码中的 key、域名、IP、主机名全部是示意占位符，不是可直接复制到生产环境的真实配置。

算法团队代码中常见的配置反模式：

```python
# 反模式 1：硬编码 API Key
if api_key == "sk-xxxx-real-key-here":
    use_premium_model()

# 反模式 2：硬编码 IP 地址
LLM_URL = "http://llm-gateway.internal.example/v1/chat/completions"
REDIS_HOST = "redis.internal.example"

# 反模式 3：散落的模型名
# arxiv_search.py
model = "gpt-4o-mini"
# report_generator.py
model = "gpt-4o"
# content_scorer.py
model = "deepseek-chat"

# 反模式 4：没有环境区分
DEBUG = True  # 生产环境也是 True
CORS_ORIGINS = ["*"]  # 生产环境也是 *
```

后果：

- 换环境要改代码
- API Key 泄漏到 Git
- 模型名散落在 20+ 文件里，换模型要全局搜索替换
- 生产环境暴露调试接口

## 重构方案

### 步骤 1：Pydantic Settings 集中管理

```python
# config/settings.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_file_encoding="utf-8",
    )

    # === 环境 ===
    ENVIRONMENT: str = "development"

    # === 数据库（必填，缺失启动报错） ===
    DATABASE_URL: str

    # === Redis ===
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""

    # === LLM（集中管理，不散落各处） ===
    LLM_API_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL_SCORING: str = "gpt-4o-mini"
    LLM_MODEL_GENERATION: str = "gpt-4o"
    LLM_MODEL_REASONING: str = "deepseek-chat"

    # === 外部服务 ===
    PROXY_ENABLED: bool = False
    PROXY_BASE_URL: str = ""
    PROXY_API_KEY: str = ""

    # === 监控 ===
    OTEL_ENABLED: bool = False

    def is_local_dev_environment(self) -> bool:
        return self.ENVIRONMENT in ("development", "local-test")

app_settings = AppSettings()
```

### 步骤 2：移除硬编码 API Key 检查

```python
# 重构前
if api_key == "sk-xxxx-real-key-here":
    use_premium_model()

# 重构后
if app_settings.LLM_API_KEY:
    use_premium_model()
```

### 步骤 3：模型名集中管理

```python
# 重构前：散落各处
# arxiv_search.py
response = await llm.chat(model="gpt-4o-mini", ...)
# report_generator.py
response = await llm.chat(model="gpt-4o", ...)

# 重构后：从配置读取
from app.config.settings import app_settings

# arxiv_search.py
response = await llm.chat(model=app_settings.LLM_MODEL_SCORING, ...)
# report_generator.py
response = await llm.chat(model=app_settings.LLM_MODEL_GENERATION, ...)
```

### 步骤 4：环境配置文件

```bash
# .env.local（本地开发，不提交 Git）
ENVIRONMENT=development
DATABASE_URL=sqlite:///./dev.db
REDIS_HOST=localhost
LLM_API_KEY=sk-dev-key

# K8s ConfigMap（test 环境）
ENVIRONMENT=volc-test
DATABASE_URL=mysql://...
REDIS_HOST=redis-service
REDIS_DB=0
LLM_MODEL_SCORING=gpt-4o-mini

# K8s Secret（生产环境秘钥）
LLM_API_KEY=sk-prod-key
REDIS_PASSWORD=xxx
```

## 配置分层原则

```text
优先级（从高到低）：
1. 系统环境变量（K8s ConfigMap/Secret 注入）
2. .env.local 文件（本地开发，不提交 Git）
3. .env 文件（默认配置模板）
4. 代码中的默认值（只给安全的默认值）
```

## .env.example 模板

```bash
# .env.example — 提交到 Git，文档化所有配置项
# 复制为 .env.local 后填入实际值

# 环境标识
ENVIRONMENT=development

# 数据库（必填）
DATABASE_URL=sqlite:///./dev.db

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=10

# LLM 配置
LLM_API_URL=
LLM_API_KEY=
LLM_MODEL_SCORING=gpt-4o-mini
LLM_MODEL_GENERATION=gpt-4o

# 监控（默认关闭）
OTEL_ENABLED=false
```

## 效果

- 换环境只需改配置文件/环境变量，不改代码
- API Key 不再出现在代码中
- 模型名集中管理，换模型只改一处
- 缺失必要配置时启动即报错，不会带着错误配置运行
