# AI 模型设计

> 本文记录 StudyPal 的 AI 层设计：模型如何接入、提示词如何组装、记忆如何影响回答、
> 以及当前实现的边界。内容以代码为准，涉及的文件路径均已标注。

## 1. 设计目标

面向小学到初中的学习者，AI 层要满足四条约束：

1. **人设优先**：6 个搭子角色必须回答得不一样，而不是同一个模型的同一套语气。
2. **记得住**：对话里值得长期记住的信息要沉淀下来，并在下一次对话中被带回去。
3. **低门槛**：默认走云端免费模型，也支持本地 Ollama，不强制用户自备大模型。
4. **零成本扩展**：记忆抽取、情绪识别等用纯规则实现，不额外消耗模型调用。

## 2. 模型接入层

核心文件：`src/ai/ai_helper.py`、`config.py`

### 2.1 两类 Provider

| provider | 调用方式 | 适用 |
|----------|----------|------|
| `openai` | `POST {base_url}/chat/completions`（OpenAI 兼容协议） | Groq、DeepSeek、智谱、OpenRouter、任意兼容接口 |
| `ollama` | `POST {base_url}/api/chat` | 本地 Ollama |

两类调用都使用独立的 `requests.Session` 并设置 `trust_env = False`，
跳过系统代理与代理环境变量，避免企业代理或本地抓包工具干扰请求。

### 2.2 13 个预设模型

`config.py` 的 `MODELS_CONFIG` 内置 13 项：

| Key | 提供商 | 说明 |
|-----|--------|------|
| `groq_llama` / `groq_mixtral` | Groq | 云端免费额度，速度最快，默认模型 |
| `deepseek_chat` / `deepseek_r1` | DeepSeek | 对话 / 推理 |
| `openrouter_deepseek` | OpenRouter | 聚合免费模型 |
| `zhipu_glm4_flash` / `zhipu_glm_z1_flash` / `zhipu_glm4` / `zhipu_glm4v` | 智谱 | 国内免费推荐，含多模态 |
| `qwen3.5_9b` / `qwen2.5_7b` / `llama3_8b` / `mistral_7b` | Ollama | 本地部署 |

每个条目包含 `name`（展示名）、`model`（API 模型标识）、`provider`、`base_url`、`api_key`。
密钥留空时回退到环境变量 `AI_API_KEY`。

### 2.3 配置优先级

`StudyPalAI._load_model_config()` 的解析顺序：

```
用户自定义配置 (users.json: ai_custom_config)
  └─> 用户选择的预设 (users.json: ai_model_key)
        └─> 环境变量 DEFAULT_MODEL_KEY
              └─> ai_config 默认值
```

`build_ai_from_user(user)` 封装了这套优先级，路由层不需要关心细节。

### 2.4 错误分层

`_call_openai_compatible()` 按 HTTP 状态码抛出带前缀的异常，前端据此给出不同提示：

| 前缀 | 触发条件 | 前端提示 |
|------|----------|----------|
| `API_KEY_INVALID` | 401 | 前往设置检查密钥 |
| `AI_AUTH_403` | 403（细分为密钥无效 / 额度用尽 / 模型未开通） | 前往设置或充值 |
| `AI_RATE_LIMIT` | 429 | 稍后再试 |
| `AI_NOT_FOUND` | 404 | 检查 API 地址与模型名 |
| `AI_SERVER_ERROR` | 5xx | 稍后重试 |

### 2.5 当前边界

- **无流式输出**：请求体固定 `stream: false`，前端要等完整回答。
- **无重试生效**：`retry_on_failure` 装饰器已定义，但未装饰任何调用函数。
- **无真实额度限制**：`ai_limit_required` 装饰器存在但未挂载到端点（见 `PRODUCT.md` 会员体系一节）。

## 3. 角色人设组装

核心文件：`src/buddy/buddy_roles.py`、`src/ai/prompt_templates.py`

`get_chat_system_prompt(role_id, user_name, memory_context, study_summary)` 把三层内容合并成一段系统提示词：

1. **角色定义**：`BUDDY_ROLES[role_id]` 的名字、性格、人设描述、适合的孩子、常用词、开场白。
2. **表达风格**：`ROLE_STYLE_RULES[role_id]`，即 99 条全局口语化规则（语气风格、场景限定、
   细节补充、表达要求、互动感五组）加上该角色专属风格段。
3. **上下文与约束**：孩子的名字、今天日期、最近学习情况、记忆上下文，以及
   「面向小学到初中、先接情绪再给办法、2-4 句短句」等输出要求。

角色 id 会先经过 `normalize_role_id()` 归一化：前端历史别名 `xuejie` → `senior`，
未知 id 兜底为 `xiaodou`，保证永远拿到完整人设而不是空提示词。

实测：小豆角色的提示词约 3345 字符，6 个角色的提示词互不相同。

## 4. 记忆系统

核心文件：`src/buddy/buddy_memory.py`、`src/buddy/memory_extractor.py`

### 4.1 三层记忆

| 层 | 内容 | 用途 |
|----|------|------|
| 用户画像 | 姓名、喜好、习惯等键值 | 长期不变的事实 |
| 场景记忆 | 带日期、类型、标签、重要度的事件 | 可检索的具体经历 |
| 对话摘要 | 每轮对话的要点 | 短期上下文 |

### 4.2 写入链路

`/api/buddy/quick-chat` 在拿到回答后调用 `record_memories()`：

```
对话文本 ──> extract_memories() ──> 结构化记忆 ──> BuddyMemory.add_scene()
                  │
                  └─ 命中词表：科目 / 学业事件 / 情绪（正负分离）/ 目标意愿
```

- **纯规则匹配，不调用大模型**：零延迟、零成本、行为可预测、可单元测试。
- **寒暄不入库**：`你好`、`在吗`、`嗯嗯` 等会被丢弃，避免噪音挤掉有用信息。
- **重要度分级**：情绪与考试事件（4）> 科目与目标（3）> 普通提及（2）。
- 实测单次抽取约 0.005 ms。

### 4.3 读取链路

构造提示词时调用 `build_context_for_ai()`，把画像、近期场景、相关记忆拼成文本注入系统提示词。
对话中若有关键词命中，`recall(topic)` 会优先返回相关场景。

### 4.4 主动关心

核心文件：`src/buddy/caring_engine.py`

关心事件由规则触发（早安、久未学习、情绪低落、过度学习、深夜、周复盘等），
每种类型有独立冷却时间，冷却状态持久化在 `data/caring_state.json`，
避免进程重启后重复推送。前端在仪表盘「搭子来找你啦」卡片中展示，最多 3 条。

## 5. 数据存储

核心文件：`src/utils/file_lock.py`

- 所有数据以 **JSON 文件**存放在 `data/`，不使用数据库。
- 读写通过 `atomic_read_json` / `atomic_write_json` 封装；Windows 用 `msvcrt`、Linux/macOS 用 `fcntl` 加锁。
- 用户账号存于 `src/data/users.json`（已移出版本控制），Token 签名密钥存于 `data/.signing_key`，多 worker 部署时通过原子 `link()` 协商同一把密钥，或用环境变量 `SECRET_KEY` 直接指定。

### 数据文件一览

| 文件 | 内容 |
|------|------|
| `data/ai_history.json` | AI 对话历史 |
| `data/buddy_memory.json` | 三层记忆 |
| `data/caring_state.json` | 关心冷却状态 |
| `data/challenges.json` | 我的挑战（学段、挑战、学科、成绩） |
| `data/diary.json` | 日记与情绪 |
| `data/study_plans.json` | 学习计划 |
| `data/study_tracker.json` | 学习时段与连续天数 |
| `data/tasks.json` | 待办任务 |
| `data/achievements.json` | 成就进度 |
| `data/timeline.json` | 成长时间线 |
| `data/model_config.json` | 模型配置 |
| `src/data/users.json` | 用户账号（不在版本控制中） |

> 注意：JSON 文件方案适合单机、小规模使用；多 worker 并发写同一文件时，
> 现有实现「先删后改名」并非严格原子（见 `PERFORMANCE.md` 的已知问题）。

## 6. 扩展指引

- **新增预设模型**：在 `config.py` 的 `MODELS_CONFIG` 加一项，并在 `.env.example` 登记 key。
- **新增角色**：在 `BUDDY_ROLES`、`ROLE_STYLE_RULES`、`BUDDY_EXPLAIN_PROMPTS` 三处同步添加，
  并同步前端 `dashboard.js` 的 `BUDDY_DATA`（`tests/test_password_change.py` 会校验键集合一致）。
- **调整记忆规则**：改 `memory_extractor.py` 的词表，并补 `tests/test_memory_wiring.py` 用例。
