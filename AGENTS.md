# StudyPal 项目说明（供 AI 协作与人类维护者共同阅读）

## 这是什么

面向小学到初中学生的 AI 学习搭子 Web 应用：Flask 后端 + 原生前端单页应用，
数据存 JSON 文件，不需要数据库，也没有前端构建步骤。

## 目录约定

```
app.py            应用工厂与启动入口
config.py         全局配置（环境变量、模型清单、常量）
studypal/
  auth/           账号、密码哈希、Token
  storage/        JSON 原子读写与数据文件定位
  buddy/          搭子角色、人设提示词、记忆
  study/          学习计时与统计
  diary/          日记与情绪量表
  tasks/          待办任务
  achievements/   成就系统
  api/             HTTP 接口（按领域拆分的 Blueprint）
templates/        Jinja 模板
static/           前端资源（CSS 设计令牌 + 原生 JS）
tests/            pytest 回归测试
data/             运行时数据（不入库）
```

## 硬性约定

1. **中文优先**：对话、注释、文档用简体中文；代码标识符用英文。
2. **数据原子写入**：所有 JSON 写入都走 `studypal.storage.atomic_write_json`，
   不允许直接 `open(..., 'w')` 覆盖数据文件。
3. **只读接口不得写盘**：读取统计类函数不得修改持久化状态。
4. **认证**：需要登录的接口用 `@login_required`；可选登录用 `@optional_login`。
   未登录请求不得读取或改写任何已有账号的数据。
5. **颜色只来自令牌**：前端 CSS 只能引用 `static/css/tokens.css` 里的变量。
6. **先测试后实现**：新增行为先在 `tests/` 里写失败用例。

## 常用命令

```bash
python app.py                 # 启动开发服务器（默认 5000 端口）
python -m pytest tests/ -q    # 运行测试
```
