# 数据与存储

> 本文记录 StudyPal 的数据结构、存储方式与读写契约。
> 内容以代码为准；具体字段以各模块的 `DEFAULT_DATA` / `to_dict()` 为最终依据。

## 1. 存储选型

| 项目 | 现状 |
|------|------|
| 存储引擎 | **JSON 文件**（无数据库） |
| 位置 | 项目根目录的 `data/`，用户账号在 `src/data/` |
| 读写封装 | `src/utils/file_lock.py` 的 `atomic_read_json` / `atomic_write_json` |
| 并发 | 单机、单进程为主；多 worker 时依赖原子替换 |
| 备份 | `GET /api/data/export` 打包为 ZIP |

为什么不用数据库：项目定位是单机小规模学习陪伴应用，JSON 文件部署简单、
可直接查看与备份。数据量增长后需要迁移（见第 6 节）。

## 2. 文件清单

| 文件 | 内容 | 主要写入方 |
|------|------|-----------|
| `data/ai_history.json` | AI 对话历史（会话 + 消息） | `src/modules/ai_memory.py` |
| `data/buddy_memory.json` | 三层记忆（画像 / 场景 / 摘要） | `src/buddy/buddy_memory.py` |
| `data/caring_state.json` | 主动关心冷却状态 | `src/buddy/caring_engine.py` |
| `data/challenges.json` | 我的挑战（学段、挑战、学科、成绩、里程碑、时间线） | `src/modules/challenge_manager.py` |
| `data/diary.json` | 日记与情绪条目 | `src/diary/diary.py` |
| `data/study_plans.json` | 学习计划 | `src/modules/plan_generator.py` |
| `data/study_tracker.json` | 学习时段、今日累计、连续天数 | `src/study/study_tracker.py` |
| `data/tasks.json` | 待办任务 | `src/modules/task_manager.py` |
| `data/achievements.json` | 成就进度与积分 | `src/modules/achievements.py` |
| `data/timeline.json` | 成长时间线事件 | `src/modules/timeline.py` |
| `data/model_config.json` | 模型配置 | `routes/ai_model.py` |
| `data/user_moods.json` | 心情槽位（5 预设 + 3 自定义，LRU） | `src/diary/diary.py` |
| `data/.signing_key` | Token 签名密钥（32 字节） | `src/auth/auth.py` |
| `src/data/users.json` | 用户账号（不在版本控制中） | `src/auth/auth.py` |

> `data/` 与 `src/data/` 已被 `.gitignore` 忽略；运行时自动创建。

## 3. 读写契约

### 3.1 原子写入

```python
# 写同目录临时文件 -> fsync -> os.replace（原子替换）
atomic_write_json(path, data)
```

- **不得**先删除目标文件再改名：两步之间崩溃会丢数据，读者还会看到文件缺失。
- 临时文件命名带进程号与对象 id，避免并发写互相覆盖。
- 失败时清理临时文件并原样抛出异常。

### 3.2 读取容错

```python
atomic_read_json(path, default)   # 文件不存在或 JSON 损坏时返回 default
```

### 3.3 只读契约

读取类方法（如 `get_today_hours()`、`get_stats()`）**不得修改状态**。
历史问题：跨天检查曾顺带把连续打卡 +1 且不落盘，导致打开页面就虚增天数。
现在连续天数只在 `end_session()` 时更新并持久化。

## 4. 关键数据结构

### 4.1 用户账号（`src/data/users.json`）

```json
{
  "kid@example.com": {
    "id": 1,
    "email": "kid@example.com",
    "password_hash": "pbkdf2_sha256$200000$<盐>$<密钥>",
    "nickname": "小同学",
    "subscription_tier": "free",
    "ai_model_key": "groq_llama",
    "ai_custom_config": null,
    "grade_mode": "middle",
    "current_role_id": "xiaodou",
    "current_streak": 0,
    "created_at": "2026-12-10T14:00:00"
  }
}
```

### 4.2 学习记录（`data/study_tracker.json`）

```json
{
  "sessions": [
    {"start": "...", "end": "...", "duration": 25.1, "subject": "数学", "date": "2026-12-10"}
  ],
  "today_start": null,
  "today_minutes": 0,
  "streak_days": 3,
  "last_study_date": "2026-12-10",
  "last_active_time": "..."
}
```

### 4.3 日记（`data/diary.json`）

```json
{
  "entries": [
    {"id": "20261210140000", "date": "2026-12-10", "emotion_level": 7,
     "emotion_label": "兴奋", "study_feeling": "充实",
     "biggest_event": "数学小测考了 95", "words_to_buddy": "开心"}
  ],
  "tags": ["学习", "生活"]
}
```

### 4.4 挑战（`data/challenges.json`）

```json
{
  "user_grade_mode": "primary",
  "active_challenge_id": "ch_1a2b3c4d",
  "challenges": [
    {"id": "ch_1a2b3c4d", "name": "期中考试", "grade_mode": "primary",
     "subjects": [{"id": "sub_...", "name": "数学森林", "full_score": 100,
                   "current_score": 0, "scores_history": []}],
     "milestones": [], "timeline": []}
  ]
}
```

## 5. 数据生命周期

| 场景 | 行为 |
|------|------|
| 首次启动 | 各模块以默认结构创建文件 |
| 日记删除 | `DELETE /api/diary/<id>` 立即从文件移除 |
| 对话保存 | 每个用户最多保留最近 20 条（`routes/buddy.py`）|
| AI 调用失败 | 本次新建的空会话被回滚删除 |
| 心情槽位淘汰 | 自定义满 3 个后按 LRU 淘汰，归档到 history（上限 200）|
| 数据导出 | `GET /api/data/export` 打包 ZIP 下载 |

## 6. 已知限制与演进方向

- **全量读写**：每次修改重写整个文件，数据量大后线性变慢。
- **无并发写合并**：多进程同时读-改-写可能丢失更新（需要锁文件或乐观版本号）。
- **无加密**：静态文件明文存储，含孩子的日记内容，部署时应依赖磁盘/卷加密。
- **迁移路径**：若数据量或用户数增长，建议按日期分片或迁移到 SQLite，并保留导出接口。
