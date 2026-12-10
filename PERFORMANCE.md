# 性能基线

> 本文记录 StudyPal 的性能实测数据与已知瓶颈，用于后续优化对比。
> 测量环境：Windows、Python 3.14、Flask 测试客户端（不含网络往返）。
> 复测方式见文末「如何复测」。

## 1. 当前实测

### 1.1 启动

| 指标 | 数值 |
|------|------|
| 导入 app 并完成蓝图注册 | **0.50 s** |

### 1.2 端点延迟（中位数，7 次采样，测试客户端）

| 端点 | 中位数 | 最大值 |
|------|--------|--------|
| `GET /api/health` | 0.1 ms | 0.8 ms |
| `GET /api/buddy/status` | 0.1 ms | 0.3 ms |
| `GET /api/buddy/roles` | 0.1 ms | 0.3 ms |
| `GET /api/study/stats` | 0.1 ms | 0.2 ms |
| `GET /api/buddy/memory` | 0.1 ms | 0.2 ms |
| `GET /api/diary` | 0.2 ms | 0.3 ms |
| `GET /api/tasks` | 0.2 ms | 1.1 ms |
| `GET /api/achievements` | 0.2 ms | 0.9 ms |
| `GET /api/recommend/daily` | 0.2 ms | 5.3 ms |
| `GET /api/insights/insight-summary` | 0.2 ms | 0.2 ms |
| `GET /api/challenges` | 0.3 ms | 6.1 ms |
| `GET /api/home` | 0.4 ms | 9.1 ms |

所有被探测端点的中位数都在 1 ms 以内。最大值里的尖峰来自首次加载 JSON 与模块懒加载，
不是稳定开销。

### 1.3 纯计算

| 指标 | 数值 |
|------|------|
| 组装一次角色提示词（小豆，约 3345 字符） | < 0.01 ms |
| 从一句话抽取记忆 | 0.005 ms |

### 1.4 资产体积

| 资产 | 体积 |
|------|------|
| `templates/dashboard.html` | 67 KB |
| `static/js/dashboard.js` | 82 KB |
| `static/js/pages/challenges.js` | 57 KB |
| `static/css/dashboard.css` | 62 KB |
| `static/js/api.js` | 13 KB |

### 1.5 代码规模

| 语言 | 文件 | 行数 |
|------|------|------|
| Python | 65 | 16 539 |
| JavaScript | 5 | 4 154 |
| CSS | 5 | 3 547 |
| HTML | 5 | 2 569 |

## 2. 主要开销在哪里

1. **AI 调用是唯一的数量级开销**：无流式输出时，用户要等完整回答，延迟取决于第三方模型
   （秒级），本地逻辑都在毫秒以下。
2. **JSON 全量读写**：每次修改都把整个文件序列化落盘。数据量小时可忽略，
   学习记录累积后会线性变慢。
3. **单文件前端**：`dashboard.js` 82 KB、`dashboard.html` 67 KB 一次加载，
   对孩子常用的低端设备有一定压力。

## 3. 已知瓶颈与优化候选

| 优先级 | 问题 | 建议 |
|--------|------|------|
| 高 | AI 无流式输出 | 增加 SSE 流式返回，缩短首字等待 |
| 中 | JSON 全量读写 | 学习记录按日期分片，或引入轻量索引 |
| 中 | 前端两个大文件 | 按页面拆分脚本，启用压缩 |

### 已优化（v3.3.0）

- `atomic_write_json` 由「先删后改名」改为同目录临时文件 + `os.replace`，
  写入不再有丢数据窗口（原子性回归测试：`tests/test_file_lock_atomic.py`）。
- 移除 `/api/home`、`/api/buddy/roles` 的重复注册，路由匹配少一轮无谓查找。
- 只读接口不再因跨天检查而改写连续打卡状态（消除了每次请求的隐式写）。

## 4. 如何复测

在项目根目录运行（会先备份 `data/`，测完还原）：

```bash
python -m pytest tests/ -q
```

端点延迟用 Flask 测试客户端循环计时即可复现；数据与代码规模用：

```bash
# 统计 Python 行数（排除虚拟环境）
find . -name "*.py" -not -path "./.venv/*" -not -path "*/__pycache__/*" | xargs wc -l
```

> 性能数字随机器与依赖版本变化，比较时应固定环境，只看相对变化。
