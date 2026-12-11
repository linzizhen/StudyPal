# StudyPal

面向 **小学到初中** 学生的 AI 学习搭子 Web 应用。后端 Flask，前端原生 JavaScript 单页应用，
数据存 JSON 文件，不需要数据库，也没有前端构建步骤。

## 功能

- **6 种性格搭子**：小豆（温柔）、阿燃（热血）、小老师（耐心）、小夜（安静）、戏精（幽默）、阿正（理性），
  每个角色有独立人设提示词，同一个问题会得到不同性格的回答。
- **搭子的记忆**：对话后按规则抽取值得长期记住的信息（科目、考试、情绪、目标），下次对话自动带进上下文。
- **学习计时**：开始 / 结束一次学习，自动记录时长、连续打卡、本周统计。
- **心情日记**：10 档情绪量表，记录与回顾。
- **待办任务**：增删改查与完成率统计。
- **成就徽章**：按学习次数、任务数、连续天数、日记数自动解锁。
- **多模型 AI**：预设 Groq / DeepSeek / 智谱 / OpenRouter / Ollama，也可接任意 OpenAI 兼容接口。

## 技术栈

| 层 | 选型 |
|----|------|
| 后端 | Flask 3 + Blueprint |
| 前端 | 原生 HTML / CSS / JavaScript（SPA，无构建步骤） |
| 数据 | JSON 文件 + 原子写入（临时文件 + `os.replace`） |
| 认证 | 自制 HMAC-SHA256 Token + PBKDF2 密码哈希（非 JWT） |
| AI | OpenAI 兼容接口 + Ollama |

## 快速开始

```bash
git clone https://github.com/linzizhen/StudyPal.git
cd StudyPal
python -m venv .venv
.venv\Scripts\activate           # Windows
source .venv/bin/activate        # macOS / Linux
pip install -r requirements.txt

cp .env.example .env            # Windows: copy .env.example .env
# 编辑 .env，至少填写 AI_API_KEY
python app.py
```

打开 <http://localhost:5000>。

## 配置

| 变量 | 说明 |
|------|------|
| `AI_API_KEY` | AI 服务密钥（调用云端模型时必填） |
| `DEFAULT_MODEL_KEY` | 默认模型 key，默认 `groq_llama` |
| `SECRET_KEY` | Token 签名密钥；多 worker 部署必须显式设置 |
| `HOST` / `PORT` | 监听地址与端口，默认 `0.0.0.0:5000` |
| `FLASK_DEBUG` | 是否开启调试 |
| `CORS_ORIGINS` | 允许的跨域来源，默认 `*` |
| `AI_TIMEOUT` | AI 请求超时（秒） |
| `OLLAMA_BASE_URL` | 本地 Ollama 地址 |

## 目录结构

```text
StudyPal/
├── app.py                  # 应用工厂与启动入口
├── config.py               # 全局配置（模型清单、常量）
├── requirements.txt
├── studypal/
│   ├── auth/               # 账号、密码哈希、Token、登录装饰器
│   ├── storage/            # JSON 原子读写与数据文件定位
│   ├── buddy/              # 角色定义、人设提示词、三层记忆
│   ├── study/              # 学习计时与统计
│   ├── diary/              # 日记与 10 档情绪量表
│   ├── tasks/              # 待办任务
│   ├── achievements/       # 成就系统
│   ├── ai/                 # AI 客户端、对话历史
│   └── api/                # HTTP 接口（按领域拆分的 Blueprint）
├── templates/              # index.html、auth/login.html、auth/register.html
├── static/
│   ├── css/                # tokens.css（设计令牌）、app.css
│   └── js/                 # api.js、app.js
├── tests/                  # pytest 回归测试
└── data/                   # 运行时 JSON（不入库）
```

## API 概览

| 分组 | 端点 |
|------|------|
| 账号 | `POST /api/auth/register`、`POST /api/auth/login`、`GET/PUT /api/auth/me`、`POST /api/auth/password` |
| 搭子 | `GET /api/buddy/roles`、`POST /api/buddy/role/switch`、`POST /api/buddy/chat`、`GET /api/buddy/level`、`GET /api/buddy/memory` |
| 学习 | `POST /api/study/start`、`POST /api/study/stop`、`GET /api/study/stats` |
| 日记 | `GET /api/diary`、`POST /api/diary`、`DELETE /api/diary/<id>`、`GET /api/diary/emotions`、`GET /api/diary/review`、`GET /api/diary/curve` |
| 任务 | `GET/POST /api/tasks`、`PUT/DELETE /api/tasks/<id>`、`POST /api/tasks/<id>/complete`、`GET /api/tasks/stats` |
| 成就 | `GET /api/achievements` |
| AI | `GET /api/models`、`GET /api/models/current`、`POST /api/models/select`、`POST /api/models/custom`、`POST /api/models/test`、`GET/POST /api/history`、`POST /api/ask` |
| 健康检查 | `GET /api/health` |

## 开发与测试

```bash
python -m pytest tests/ -q
```

测试使用独立临时数据目录，不会改动真实 `data/`。

## 文档

- [PRODUCT.md](PRODUCT.md)：产品说明与角色、量表定义
- [AI_MODEL_DESIGN.md](AI_MODEL_DESIGN.md)：AI 接入、人设组装、记忆与数据结构
- [SECURITY.md](SECURITY.md)：认证授权、多用户隔离与已知风险
- [PERFORMANCE.md](PERFORMANCE.md)：性能基线
- [CHANGELOG.md](CHANGELOG.md)：变更记录
