# AI 模型设计

> 记录 StudyPal 的 AI 层：如何接入模型、如何组装人设、记忆如何影响回答。

## 1. 设计目标

1. **人设优先**：6 个角色要回答得不一样，而不是同一套语气。
2. **记得住**：值得长期记住的信息要沉淀，并在下次对话带回上下文。
3. **低门槛**：默认云端免费模型，也支持本地 Ollama。
4. **零成本扩展**：记忆抽取、情绪识别都用规则实现，不额外消耗模型调用。

## 2. 模型接入（`studypal/ai/client.py`、`config.py`）

### 2.1 两类 Provider

| provider | 调用方式 | 适用 |
|----------|----------|------|
| `openai` | `POST {base_url}/chat/completions` | Groq、DeepSeek、智谱、OpenRouter、任意兼容接口 |
| `ollama` | `POST {base_url}/api/chat` | 本地 Ollama |

两种调用都用独立 `requests.Session` 且 `trust_env = False`，跳过系统代理。

### 2.2 预设模型（`models_config()`）

| Key | 说明 |
|-----|------|
| `groq_llama` | Llama 3.3 70B（Groq），默认 |
| `deepseek_chat` / `deepseek_reasoner` | DeepSeek 对话 / 推理 |
| `zhipu_glm_flash` / `zhipu_glm4` | 智谱 GLM |
| `openrouter_free` | OpenRouter 免费模型 |
| `ollama_qwen` / `ollama_llama3` | 本地 Ollama |

另有「自定义模型」：用户可填任意 API 地址 + 模型名 + 密钥。

### 2.3 配置优先级

```
用户自定义模型 (custom_model)
  └─> 用户选择的预设 (model_key)
        └─> 环境变量 DEFAULT_MODEL_KEY
```

`build_ai_for_user(user)` 封装了这套顺序；未登录时只使用环境默认，**绝不读取他人配置**。

### 2.4 错误分层

| 前缀 | 触发 | 前端提示方向 |
|------|------|--------------|
| `API_KEY_MISSING` | 未配置密钥 | 去设置填写 |
| `API_KEY_INVALID` | 401 | 检查密钥 |
| `AI_AUTH_403` | 403 | 密钥 / 权限 / 额度 |
| `AI_NOT_FOUND` | 404 | 检查地址与模型名 |
| `AI_RATE_LIMIT` | 429 | 稍后再试 |
| `AI_SERVER_ERROR` | 5xx | 服务端异常 |
| `AI_TIMEOUT` / `AI_NETWORK` | 超时 / 连接失败 | 检查网络或代理 |

### 2.5 当前边界

- 无流式输出（`stream: false`），要等完整回答。
- 无自动重试与熔断。
- 无真实额度限制（`SUBSCRIPTION_LIMITS` 常量尚未接入校验）。

## 3. 人设组装（`studypal/buddy/persona.py`）

`build_system_prompt(role_id, user_name, memory_context, study_summary)` 合并三层内容：

1. **角色定义**：名字、性格、人设、适合的孩子、常用词、开场白。
2. **专属风格**：`BUDDY_ROLES[role_id]["style"]`。
3. **上下文与共同规则**：日期、昵称、学习情况、记忆上下文，以及「面向小学到初中、
   先接情绪再给办法、2-4 句短句、不用书面词」等约束。

`normalize_role_id()` 先归一化 id（`xuejie` → `senior`，未知值兜底小豆），保证永远拿到完整人设。

## 4. 记忆系统（`studypal/buddy/memory.py`）

### 4.1 三层

| 层 | 内容 | 用途 |
|----|------|------|
| `profile` | 姓名、偏好等长期事实 | 稳定画像 |
| `scenes` | 带日期、类型、标签、重要度的事件 | 可检索的具体经历 |
| `notes` | 近期情绪等短周期信息 | 关怀与提示词 |

### 4.2 写入

`/api/buddy/chat` 成功后调用 `record_memories()`：

```
对话 ──> extract_memories() ──> 结构化记忆 ──> BuddyMemory.add_scene()
              └─ 命中词表：科目 / 学业事件 / 情绪（正负分离）/ 目标意愿
```

- 纯规则匹配，不调用大模型，零延迟零成本。
- 寒暄（「你好」「嗯嗯」）不入库，避免噪音挤掉有用信息。
- 重要度：情绪与考试事件 4 > 科目与目标 3 > 普通提及 2。
- 最多保留 300 条场景，防止文件无限增长。

### 4.3 读取

`build_context()` 输出画像、近期备注与高重要度场景，注入系统提示词。
`search(keyword)` 供「翻一翻记忆」使用。

## 5. 数据结构

所有数据为 JSON 文件，位于 `data/`，通过 `studypal/storage` 原子读写。

| 文件 | 内容 |
|------|------|
| `users.json` | 账号（含 PBKDF2 哈希、模型配置、学习目标） |
| `study_tracker.json` | 学习时段、连续天数、当前计时 |
| `diary.json` | 日记条目 |
| `tasks.json` | 待办任务 |
| `achievements.json` | 成就解锁时间 |
| `buddy_memory.json` | 三层记忆 |
| `ai_history.json` | AI 对话历史 |
| `.signing_key` | Token 签名密钥（未设置 SECRET_KEY 时生成） |

## 6. 扩展指引

- **新增预设模型**：在 `config.models_config()` 加一项，并在 `.env.example` 登记 key。
- **新增角色**：`BUDDY_ROLES` 加定义，前端 `renderBuddy` 自动读取 `/api/buddy/roles`，无需改前端。
- **调整记忆规则**：改 `memory.py` 的词表，并在 `tests/test_domains.py` 补用例。
