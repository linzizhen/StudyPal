# Changelog

所有重要的版本更新都会记录在此文件中。

格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/) 规范。

## [Unreleased]

### Added

- **设计令牌体系**：新增 `static/css/tokens.css`（基础色板 / 语义色 / 组件令牌三层），
  全部 CSS 的颜色改为引用令牌，低对比文字色提升到 WCAG AA
- **统一视觉层**：新增 `static/css/refresh.css`，按 Claymorphism 方向统一卡片、按钮、
  表单、导航、聊天气泡，并补齐触控目标、焦点可见与动效降级
- 新增 `tests/test_design_system.py`：强制「颜色只来自令牌」、语义色对比度 ≥ 4.5:1、
  令牌最先加载、减少动效与焦点可见
- 前端视觉重构设计规格：`docs/specs/2026-12-10-frontend-design-refresh-design.md`

- **排版阶梯**：字号由 29 种散值收敛为 7 档令牌（12/14/16/20/24/32/40），
  半像素字号（12.5/13.5/14.5px）清零；24 个卡片标题由 `div`/`span` 改为 `h2` 语义标签
- **4px 间距栅格**：全部 padding/margin/gap 吸附到 4 的倍数，新增 `--space-5` 与
  密度令牌（`--card-padding` / `--card-padding-compact` / `--stack-gap` / `--section-gap`）
- **断点收敛**：媒体查询只保留 375 / 768 / 1024 三档，合并重复的 768px 块
- 新增 `tests/test_design_system.py` 的间距栅格、断点集合、密度令牌与字号阶梯断言
- 布局设计规格：`docs/specs/2026-12-10-layout-grid-refresh-design.md`

- **成长页重制**：顶部改为三张等宽指标卡（连续打卡 / 本周学习 / 本周星星），
  各科进度与我的足迹接入真实数据，空状态统一为「图标 + 说明 + 行动按钮」
- **仪表盘接线**：四个概览指标、今日目标进度与连续打卡徽章读取 `/api/study/stats`
  与 `/api/tasks/stats`；后端学习状态补 `total_sessions`
- **统计页接线**：四个指标与三个环形图按真实数据绘制（按圆周长计算进度弧）
- **番茄钟页接线**：今日番茄数、累计次数、累计分钟与连续天数
- **搭子页接线**：等级、亲密度进度与今日陪伴时长读取 `/api/buddy/role/level`
- **设置真实读写**：学习目标保存到档案（`daily_goal_minutes`），专注时长存本地，
  进入设置页时回填，保存不再是假提示（`tests/test_settings_wiring.py`）
- **指标卡规范**：emoji 图标全部替换为内联 SVG，数值与单位拆分为 `.stat-number` /
  `.stat-unit`；搭子列表头像改为姓名首字
- **语义标题**：7 个页面标题统一为 `h1`，挑战页页头补齐说明文字

### Fixed

- 修复登录页、注册页、挑战页与日记页去掉焦点样式（`outline: none`）却没有替代的问题
- 修复记忆本、待办、日记的空状态只有一句占位文字、没有下一步入口的问题
  （含 JS 动态渲染的空状态）
- 修复日记页「历史记录」按钮无任何反应
- 修复指标卡图标混用 emoji、数值缺少单位的问题
- 修复匿名请求可读写他人账号：`/api/buddy/quick-chat` 缺少 `@auth_optional`，未登录时回退到
  `users.json` 的第一个用户；`routes/ai_model.py` 的游客分支同样直接返回第一个用户，
  未登录也能改写真实账号的模型配置。现在游客使用环境默认配置，模型配置接口要求登录
  （`tests/test_user_isolation.py`）
- 修复 `/api/home` 与 `/api/buddy/roles` 被重复注册：`routes/home.py` 返回旧角色表（「学姐」「督学」），
  与 `BUDDY_ROLES` 不一致；现不再注册 home 蓝图，两处接口各只有一个实现（`tests/test_route_uniqueness.py`）
- 修复 `atomic_write_json` 非原子：原来先 `os.remove` 再 `os.rename`，两步之间崩溃即丢数据；
  现改为同目录临时文件 + `os.replace` 原子替换（`tests/test_file_lock_atomic.py`）
- 修复只读操作虚增连续打卡：`get_today_hours()` 等读取接口会经 `_check_new_day()` 改写 `streak_days`；
  现在连续天数只在结束学习时段时更新并落盘（`tests/test_study_tracker_readonly.py`）
- 修复 AI 调用失败后遗留空会话：`ask()` 先建会话再调模型，失败时不回收；
  现改为拿到回答后才创建并落库，失败时回滚本次新建的会话（`tests/test_ai_failure_cleanup.py`）
- 修复日记回顾的情绪筛选仍按 5 档映射：10 档量表下 6~10 档永远筛不到、4/5 档被误判为 happy；
  分组改由 `DiaryEntry.EMOTION_FILTER_GROUPS` 统一定义，并支持中文标签与数字档位精确筛选
  （`tests/test_diary_review_filter.py`）
- 修复仪表盘重复 id：`stat-hours`、`intimacy-fill` 各出现两次（`tests/test_dashboard_markup.py`）
- 稳定并发签名密钥测试：整套并行跑时偶发超时，整轮失败后重试一次，避免环境抖动误报

### Docs

- 新增 `AI_MODEL_DESIGN.md`：模型接入、配置优先级、错误分层、人设组装、三层记忆与数据结构
- 新增 `SECURITY.md`：认证授权、多用户隔离原则、密钥保护、已修复问题与残留风险
- 新增 `DATA_AND_STORAGE.md`：数据文件清单、原子读写契约、关键数据结构与生命周期
- 新增 `PERFORMANCE.md`：启动耗时、端点延迟、资产体积、代码规模与瓶颈分析
- 端点数量随重复注册清理由 112 更新为 110；测试规模更新为 25 个文件、309 项用例

### Changed

- **产品方向重新定义**：由「考研陪伴应用」改为面向**小学到初中**学生的学习陪伴应用
  - 学段收敛为小学（`primary`）与初中（`middle`），移除高中（`high`）
  - 移除「目标院校 / 目标专业 / 分数线 / 考试倒计时」概念
  - 仪表盘与「考研目标页」改为「我的成长页」：连续打卡天数 + 本周小星星
  - 学科体系更换为小学/初中科目（语文、数学、英语、科学、物理、化学）
  - 「学姐」角色改为「小老师」；「小夜」去掉熬夜导向
  - 成就系统移除 12 个考研专属成就，替换为习惯养成向成就
  - 学习计划与每日推荐的措辞去考研化

### Added

- **搭子人设链路接通**：6 个角色均获得完整人设提示词
  - 新增 `get_chat_system_prompt()`，把角色定义、99 条口语化规则与专属风格合并为对话提示词
  - 新增 `normalize_role_id()`，统一处理前端历史别名（`xuejie` → `senior`）
  - `/api/buddy/quick-chat` 改为使用完整人设，此前仅使用 2 句话的降级提示词且缺少 2 个角色
- **回归测试套件**：新增 `tests/`（16 个文件、255 项用例），覆盖端点健康度、认证安全、日记契约、角色人设、产品方向、前端成长、记忆接线、主动关心、持久化、修改密码、界面可访问性、部署配置、文档一致性与死链路清理
- **安全加固**
  - 密码哈希由无盐 SHA-256 改为 PBKDF2-HMAC-SHA256（20 万次迭代 + 随机盐），旧哈希在登录时自动升级
  - Token 由「只解析不校验」改为 HMAC-SHA256 签名校验，修复身份伪造漏洞
  - `src/data/users.json` 移出版本控制，清除 15 个自动化测试残留账号
- **搭子的记忆本**：新增三层记忆（用户画像 / 场景记忆 / 对话摘要）与「记忆本」页面
  - 新增 `src/buddy/memory_extractor.py`，从对话按规则抽取值得长期记住的信息并写入，寒暄等噪音不写入（`4b22ed5`）
  - 新增 `GET/POST /api/buddy/memory`（记忆概览 / 新增场景记忆）与 `GET /api/buddy/memory/search`（按主题搜索）
- **修改密码**：新增 `POST /api/auth/password`（原密码 + 新密码）与「设置」页改密入口，此前项目无任何改密能力（`42f4bc5`）
- **日记 / 任务服务端落库**：日记与任务改为服务端 JSON 存储，并接入搭子的记忆本（`34ea918`）
- **主动关心冷却持久化**：关心触发状态落盘至 `data/caring_state.json` 并呈现到界面（`2cee779`）
- **我的挑战接入主界面**：把此前不可达的挑战模块接进主界面（`static/js/api.js` + `pages/challenges.js` + `challenge.css`）（`6c40525`）

### Fixed

- 修复 9 个返回 500 的端点
  - `routes/buddy.py` 的 3 个角色端点因 `get_buddy` 未在模块层导入而抛 NameError
  - `src/routes/auth_routes.py` 与 `routes/buddy.py` 共 11 处装饰器顺序写反，导致 `@auth_required` 从未生效
  - `src/modules/daily_recommender.py` 调用了 `StudyTracker` 上不存在的 `get_today_subjects`
- 修复 `POST /api/buddy/achievement` 不带 `sub_key` 时 500：`_get_random_message` 对 dict 模板调用 `random.choice`，抛 `KeyError`
- 修复过度学习提醒无冷却：`overwork` 未登记在 `CARING_TYPES`，`_check_cooldown` 对它恒返回可触发，导致每次请求都重复推送
- 修复 `POST /api/diary` 任何请求都 500：`add_entry` 签名与调用方关键字不匹配
- 修复 `GET /api/insights/weekly-insight` 的写副作用：只读请求会经 AI 自动创建空会话
- 修复情绪量表契约冲突：`EMOTION_LABELS` 此前被引用但未定义；`insights.py` 用 5 元素数组索引 10 档量表导致 `IndexError`
- 修复前端角色数据表缺 2 个角色（点「戏精」「阿正」会 JS 崩溃）与 `xuejie`/`senior` 别名断裂
- 修复未知路径不返回 404（`not_found` 未设置状态码）
- 界面可访问性：按设计判据修复 38 项可用性与可访问性缺陷（对比度、焦点可见、ARIA 标注、键盘可达等）（`e942c20`）
- 部署：根治签名密钥并发竞态（多 worker 下统一密钥），并清理 `docker-compose.yml` 中无人使用的空跑服务（`ca95cc8`）

### Removed

- 删除 SQLAlchemy 死代码层：`src/db.py`、`src/db_service.py`、`src/migrate.py`、`src/models/`
- 删除 5 个零引用孤儿模块：`validators.py`、`role_identity.py`、`buddy_tools.py`、`option_parser.py`、`buddy_conversations.py`
- 删除陈旧日志与失效文件：`flask.err`、`test_results.txt`、`package-lock.json`
- 删除前端死链路资源（约 5548 行）并修复由此产生的静态资源 404（`9d68e09`）

### Docs

- 重写 `README.md`：结构与 API 清单以代码为准（112 个 `/api/*` 端点、13 个预设模型、53 个成就、10 档情绪量表、两学段学科）
- 重写 `PRODUCT.md`：技术栈改为事实描述（JSON 存储、非 JWT 的自制 Token、无支付流程），并如实标注 v3.0 的 SQLAlchemy 迁移已回退
- `DESIGN_DOC.md` 保留为历史设计稿，顶部新增与当前实现的差异对照表
- 修正文档与代码不符之处：`CONTRIBUTING.md` 的仓库名、分支指向、不存在的 CSS 文件与 LICENSE 链接；`GITFLOW.md` 的 pre-commit 配置现状；`PRODUCT.md` 的口语化规则条数（实为 99 条）与 AI 额度装饰器尚未挂载的说明

## [v3.1.0] - 2026-05-25

### Added

- **AI 模型配置功能**
  - 支持 9 种预设模型（Groq、DeepSeek、OpenRouter、Ollama）
  - 用户自定义模型配置
  - 模型连接测试功能
  - 6 种搭子性格完全兼容用户自定义模型

- **数据洞察页面**
  - 学习曲线柱状图
  - 科目分布分析
  - 情绪趋势可视化
  - 近 7/30/90 天时间切换

- **移动端优化**
  - 完整的响应式布局
  - 触摸友好的按钮和输入框
  - 底部导航适配
  - 模态框优化

### Changed

- 重构数据模型为 dataclass 格式
- 新增数据库服务层（`src/db_service.py`，已于后续提交删除）
- 优化搭子系统支持用户自定义 AI 模型
- 完善移动端样式（`static/css/mobile.css`，已于后续提交删除）

## [v3.0.0] - 2026-05-21

### Added

- **商业化版本基础架构**
  - 用户认证系统
  - 订阅等级（Free/Pro/VIP）
  - AI 调用次数限制
  - 用户数据持久化

- **6 种搭子性格系统**
  - 小豆（温柔陪伴型）
  - 阿燃（热血激励型）
  - 学姐（学霸导师型，现为「小老师」）
  - 小夜（深夜倾听型，现为「安静倾听型」）
  - 戏精（幽默搞怪型）
  - 阿正（理性分析型）

- **99 条口语化规则**
  - 自然语言风格
  - 场景限定规则
  - 细节补充规则
  - 互动感规则

## [v2.0.0] - 2026-04-27

### Added

- Flask Blueprint 架构，模块化路由
- 前端 CSS/JS 模块化分离
- 新增任务管理页面
- 新增学习计划页面
- 新增每日推荐页面
- 三层记忆系统
- 主动关心引擎
- 32 个成就徽章与积分等级系统（现为 53 个）
- 考研历程时间线（现为「成长时间线」）
- 单页应用（SPA）架构

## [v1.0.0] - 2026-04-13

### Added

- 初始版本
- 番茄钟计时器
- 基础搭子对话
- 日记系统
- 成就系统
