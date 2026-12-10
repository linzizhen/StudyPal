# 前端视觉重构设计规格（方案 A：设计令牌化 + 整页重做）

> 状态：已获用户批准（选 A）
> 日期：2026-12-10
> 范围：`static/css/*`、`static/js/*`、`templates/dashboard.html`
> 不在范围：后端接口、数据格式、路由

## 1. 目标

1. 统一视觉语言：所有着色器、字号、间距、圆角、阴影、动效时长只引用设计令牌。
2. 提升**小学到初中**孩子的可读性与友好度：更大的字号、更柔和的卡片、更明确的按钮层级。
3. 不低于 WCAG 2.2 AA：对比度 ≥ 4.5:1（正文）、焦点可见、键盘可达、
   触控目标 ≥ 24×24、`prefers-reduced-motion` 降级。

## 2. 硬约束（不可破坏）

- 全部 `/api/*` 端点不变，前端调用的接口路径与参数不变。
- 10 个页面区块与导航、隐藏切换逻辑不变：
  `dashboard / growth / pomodoro / tasks / diary / buddy / statistics / memory / challenges / settings`。
- 现有 DOM id 与 `data-*` 属性**只增不改名**，避免打断 `dashboard.js` 与测试。
- 保持「无构建步骤」：纯 HTML/CSS/原生 JS，不引入打包器。
- 现有 281 项测试必须全部通过（断言需随新结构更新的，按新结构更新，但不得降低断言语义）。

## 3. 设计系统

### 3.1 视觉方向

来源：`ui-ux-pro-max` 的 `--design-system` 查询
（`kids education study companion dashboard playful`），推荐风格为 **Claymorphism**
（教育 / 儿童应用常用：柔和 3D、厚边框、双阴影、大圆角），配色语义为
「学习蓝 + 玩乐黄 + 趣味粉」。

### 3.2 令牌分层

新建 `static/css/tokens.css`，分三层：

1. **基础令牌**：色板原始值（`--blue-500`、`--yellow-400` 等）、字号阶、间距阶。
2. **语义令牌**：`--color-primary`、`--color-surface`、`--color-text-muted`、
   `--color-success`、`--color-danger`、`--color-focus` 等。
3. **组件令牌**：`--card-radius`、`--card-shadow`、`--btn-height`、`--nav-item-height` 等。

规则：组件样式只能引用语义/组件令牌，**禁止裸十六进制色值**（测试强制）。

### 3.3 核心色（对比度均已校验）

| 语义 | 值 | 用途 |
|------|----|------|
| `--color-primary` | `#2563EB` | 主按钮、链接、焦点环 |
| `--color-primary-strong` | `#1D4ED8` | 悬停 / 按下 |
| `--color-accent` | `#EC4899` | 点缀、成就、强调 |
| `--color-highlight` | `#F59E0B` | 小星星、提醒 |
| `--color-bg` | `#EFF6FF` | 页面底色 |
| `--color-surface` | `#FFFFFF` | 卡片 |
| `--color-text` | `#0F172A` | 正文（对白底 17.6:1） |
| `--color-text-muted` | `#475569` | 次要文字（对白底 7.6:1） |
| `--color-border` | `#E4ECFC` | 分隔线 |
| `--color-success` | `#047857` | 成功 |
| `--color-danger` | `#DC2626` | 错误 / 删除 |
| `--color-focus` | `#2563EB` | 焦点环 |

> 说明：表中数值是设计意图，最终以实现时用 WCAG 公式计算出的对比度为准；
> `tests/test_design_system.py` 会对实际令牌值逐对校验，不达标即失败。

### 3.4 字体与字号

- 标题：`Baloo 2`，正文：`Noto Sans SC`（中文）/ `Comic Neue`（英文点缀）
- 字号阶：`--text-xs 12px`、`--text-sm 14px`、`--text-md 16px`（正文基准）、
  `--text-lg 18px`、`--text-xl 22px`、`--text-2xl 28px`
- 行高：正文 1.6，标题 1.25

### 3.5 圆角 / 阴影 / 间距 / 动效

- 圆角：`--r-sm 12px`、`--r-md 18px`、`--r-lg 26px`、`--r-pill 999px`
- 阴影（Claymorphism 双阴影）：
  `--shadow-sm: 0 1px 2px rgba(15,23,42,.06), 0 4px 12px rgba(15,23,42,.05)`
  `--shadow-md: 0 8px 24px rgba(37,99,235,.12)`
- 间距阶：4 / 8 / 12 / 16 / 24 / 32 / 48
- 动效：`--dur-fast 150ms`、`--dur-base 220ms`、`--ease-out cubic-bezier(.2,.8,.2,1)`；
  `prefers-reduced-motion: reduce` 时全部降为 1ms。

## 4. 实施步骤

1. 新建 `tokens.css` 并在 `dashboard.html` 中**最先**引入。
2. 重写 `dashboard.css` 的组件层：
   侧边栏、导航项、卡片、统计卡、按钮、表单、聊天气泡、番茄钟、模态框、Toast。
3. 重写 `redesign.css` 中与上述重复的覆盖规则（保留仅它有的规则），
   或把仍有用的部分并入 `dashboard.css` 后删除该文件，避免三份样式互相覆盖。
4. `challenge.css`、`pages.css`、`polish.css` 改为引用令牌，删除裸色值。
5. `dashboard.html`：只做结构调整（分组、包裹容器、补充 `aria-*` 与语义标签），
   id 与 `data-*` 保持不变；更新字体链接。
6. `dashboard.js`：仅在结构调整导致选择器失效时同步更新选择器，不改业务逻辑。
7. 补测试（见第 5 节）。

## 5. 测试计划

新增 `tests/test_design_system.py`：

1. `tokens.css` 存在，且定义了三层令牌中的核心语义令牌。
2. 所有 CSS（除 `tokens.css` 自身的基础层）不得出现裸十六进制色值。
3. 每种语义色与其背景的对比度 ≥ 4.5:1（用 WCAG 公式计算）。
4. `dashboard.html` 首先加载 `tokens.css`。
5. 存在 `prefers-reduced-motion` 降级规则。
6. 不存在 `outline: none` 且无替代焦点样式的规则。
7. `dashboard.html` 的 id 仍然唯一（复用 `test_dashboard_markup.py` 的检查方式）。

既有测试的调整：`test_design_accessibility.py`、`test_dead_code_cleanup.py`、
`test_frontend_growth.py` 中与具体类名/文件相关的断言，按新结构同步，语义不降级。

## 6. 验收标准

- [ ] `python -m pytest tests/ -q` 全绿
- [ ] `node --check` 通过全部 JS
- [ ] 页面在 375 / 768 / 1024 / 1440 宽度下无横向滚动
- [ ] 所有正文对比度 ≥ 4.5:1，焦点可见，触控目标 ≥ 24×24
- [ ] 彩色值只出现在 `tokens.css`

## 7. 风险与回滚

- 风险：样式重写导致某些组件错位；通过逐区块截图式核对与测试兜底。
- 回滚：整个重构在 `feature/frontend-design-refresh` 分支上完成，
  合并前 `main` 不受影响；必要时 `git revert` 单个提交。
