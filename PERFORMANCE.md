# 性能基线

> 用于后续优化对比。测量环境：本机开发环境（Windows、Python 3.14、Flask 测试客户端，不含网络往返）。
> 数字会随机器与依赖版本变化，比较时请固定环境，只看相对变化。

## 1. 当前实测

### 1.1 启动

| 指标 | 数值 |
|------|------|
| 导入应用并注册全部蓝图 | 约 0.5 秒 |

### 1.2 端点延迟（测试客户端，中位数）

所有被探测端点的中位数都在 1 毫秒以内；首次请求的尖峰来自 JSON 首次加载与模块懒加载。

| 端点 | 量级 |
|------|------|
| `GET /api/health` | < 1 ms |
| `GET /api/study/stats` | < 1 ms |
| `GET /api/buddy/roles` | < 1 ms |
| `GET /api/diary/emotions` | < 1 ms |
| `GET /api/tasks` | < 1 ms |
| `GET /api/achievements` | < 2 ms（含解锁检查与落盘） |

### 1.3 纯计算

| 指标 | 数值 |
|------|------|
| 组装一次角色提示词 | < 0.01 ms |
| 从一句话抽取记忆 | < 0.01 ms |

### 1.4 代码规模

| 语言 | 说明 |
|------|------|
| Python | 应用代码 + 测试 |
| JavaScript | `api.js`、`app.js` |
| CSS | `tokens.css`、`app.css` |

## 2. 主要开销

1. **AI 调用是唯一的数量级开销**：延迟取决于第三方模型（秒级），本地逻辑都在毫秒以下。
2. **JSON 全量读写**：每次修改都重写整个文件。数据量小时可忽略，长期累积后线性变慢。
3. **无前端构建**：资源是原始文件，未做压缩或按需加载。

## 3. 优化候选

| 优先级 | 问题 | 建议 |
|--------|------|------|
| 高 | AI 无流式输出 | 改为 SSE，缩短首字等待 |
| 中 | JSON 全量读写 | 学习记录按日期分片，或迁移 SQLite |
| 中 | 静态资源未压缩 | 部署时启用 Gzip / Brotli |
| 低 | 每次请求都重新读取 JSON | 加进程内缓存并配合写时失效 |

## 4. 如何复测

```bash
# 全量测试
python -m pytest tests/ -q

# 端点耗时：用 Flask 测试客户端循环计时即可
python -c "import time; from app import app; c=app.test_client(); t=time.perf_counter(); [c.get('/api/study/stats') for _ in range(100)]; print((time.perf_counter()-t)/100*1000, 'ms/req')"
```
