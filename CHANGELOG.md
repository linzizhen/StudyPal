# Changelog

所有重要变更记录在此。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)。

## [Unreleased]

## [v4.0.0] - 2026-12-11

### Changed

- **项目整体重写**：由 v3.x 的单体结构改为领域模块化结构
  - 后端拆分为 `studypal/{auth,storage,buddy,study,diary,tasks,achievements,ai,api}`
  - 前端由 5 份互相覆盖的 CSS + 2 千行单文件 JS，改为 `tokens.css` + `app.css` + `api.js` + `app.js`
  - 测试框架重建：`tests/{conftest,test_storage,test_auth,test_domains}.py`，共 30 项用例

### Added

- 统一的 10 档情绪量表（唯一定义在 `studypal/diary/service.py`）
- 搭子记忆的三层结构（画像 / 场景 / 备注）与规则式记忆抽取
- 成就系统按真实数据自动解锁
- 设计令牌体系：颜色、字号阶梯、4px 间距栅格集中在 `tokens.css`

### Fixed

- JSON 写入改为 `os.replace` 原子替换，不再有「先删后改名」的丢数据窗口
- 只读统计接口不再修改连续打卡
- 未登录请求不再读取或改写其它账号的数据
- 删除 `/api/home`、`/api/buddy/roles` 的重复注册

### Removed

- 旧的挑战、时间线、洞察、推荐等页面与对应模块（v3.x 遗留）
- 三套互相覆盖的旧样式与旧测试套件

## 历史版本

v3.x 及更早版本的详细记录见 Git 标签 `v3.7.0` 及之前的提交。
