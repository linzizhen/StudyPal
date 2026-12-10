# 安全设计

> 本文记录 StudyPal 的安全设计：认证、授权、数据保护与已修复的历史问题。
> 内容以代码为准，涉及的文件路径均已标注。

## 1. 认证

核心文件：`src/auth/auth.py`、`src/routes/auth_routes.py`

### 1.1 密码存储

- 算法：**PBKDF2-HMAC-SHA256，20 万次迭代，每用户 16 字节随机盐**
- 存储格式：`pbkdf2_sha256$<迭代次数>$<盐 hex>$<派生密钥 hex>`
- 校验使用 `secrets.compare_digest`（定时安全比较），避免时序侧信道
- 兼容旧版无盐 SHA-256 哈希：登录成功后**就地升级**为新格式

> 历史问题：早期实现为裸 `sha256(password)`，且 `sha256("123456")` 是公开已知值，
> 可用彩虹表反查。

### 1.2 Token

- 自制 Token（**非 JWT**）：`<HMAC-SHA256 签名>.<payload>`
- payload：`<user_id>:<签发时间戳>:<随机数>`，签名绑定整段 payload，
  改动 user_id 或时间戳都会校验失败
- 有效期 24 小时，校验时同样使用定时安全比较
- 签名密钥来源优先级：环境变量 `SECRET_KEY` > `data/.signing_key` 持久化文件

> 历史问题：早期 `_verify_token` 只解析 payload、从不校验签名，
> 构造 `任意串.999999.<当前时间>:任意` 即可冒充任意用户。

### 1.3 多 worker 的密钥协商

Dockerfile 使用 `gunicorn --workers 4`。多个 worker 首次启动会同时初始化密钥：

1. 写入进程私有的临时文件并 `fsync`
2. 用 `os.link()` 原子发布（目标已存在则抛 `FileExistsError`）
3. 失败者读取已发布的那份完整内容（带长度校验，必须是 32 字节）

不使用 `os.replace`：它会无条件覆盖，后写者会让先发布者的密钥失效。
文件系统不支持硬链接时退化为直接写入，此时建议用 `SECRET_KEY` 显式指定。

## 2. 授权与多用户隔离

| 装饰器 | 行为 |
|--------|------|
| `@auth_required` | 无 Bearer Token、签名无效、过期或账号禁用 → 401 |
| `@auth_optional` | 有合法 Token 则注入 `g.current_user`，否则为 None |
| `ai_limit_required` | 按订阅等级限制 AI 调用次数（**尚未挂载到端点**）|

### 2.1 隔离原则

- **未登录请求不得读取或改写任何已有账号的数据。**
- 带 `@auth_optional` 的端点，未登录时用户为 `None`，应使用环境默认配置。
- 个人配置类接口（AI 模型配置等）一律要求登录。

> 历史问题：`/api/buddy/quick-chat` 未加认证装饰器，`get_current_user()` 恒为 None 后
> 回退到 `users.json` 的第一个用户；`routes/ai_model.py` 的游客分支也直接返回第一个用户，
> 导致匿名请求可读写他人模型配置与密钥。现已修正，并由 `tests/test_user_isolation.py` 锁定。

## 3. API 密钥保护

- `GET /api/ai-model/current` 对自定义密钥只返回 `****` 掩码
- 预设模型的 `api_key` 不随 `/api/ai-model/presets` 返回
- 密钥可来自环境变量 `AI_API_KEY`，不写入仓库（`.env` 已被 `.gitignore`）

## 4. 部署安全

- `docker-compose.yml` 通过 `${SECRET_KEY:?...}` 强制要求设置签名密钥
- 生产环境应把 `CORS_ORIGINS` 设为具体域名，默认 `*` 只适合本地开发
- 容器以非 root 用户 `appuser` 运行（`Dockerfile`）

## 5. 已修复的安全问题（按时间）

| 问题 | 修复 |
|------|------|
| 密码无盐 SHA-256 | 改为 PBKDF2 + 随机盐，旧哈希登录时升级 |
| Token 无签名校验，可冒充任意用户 | HMAC-SHA256 签名 + 定时安全比较 |
| `src/data/users.json` 含真实邮箱与哈希被提交 | 移出版本控制并加入 `.gitignore` |
| 多 worker 签名密钥竞态 | 临时文件 + `os.link()` 原子发布 |
| 匿名请求读取/改写他人模型配置与密钥 | 移除"回退到第一个用户"，配置接口要求登录 |
| 装饰器顺序写反导致认证未生效 | 统一为 `@route` 之后紧跟 `@auth_required` |

## 6. 已知残留风险

- **AI 额度限制未真正生效**：`ai_limit_required` 未挂载到任何端点。
- **Token 无吊销机制**：改密码后旧 Token 在 24 小时内仍可用。
- **登录无限流**：没有防暴力破解的速率限制。
- **CORS 默认 `*`**：本地开发可接受，生产必须收紧。
