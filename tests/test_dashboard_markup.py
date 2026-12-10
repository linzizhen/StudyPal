"""
仪表盘标记结构回归测试

已实证的缺陷：templates/dashboard.html 存在重复 id。
  - stat-hours   出现在首页统计卡（约第 184 行）与番茄钟页（约第 747 行）
  - intimacy-fill 出现在聊天头部亲密度条（约第 548 行）与搭子档案卡（约第 634 行）

HTML 规范要求 id 在整个文档内唯一；重复时 document.getElementById 只命中
第一个，后续元素的脚本读写会静默作用到错误节点。

运行：
  python -m pytest tests/test_dashboard_markup.py -v
"""

import os
import re
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

DASHBOARD = os.path.join(PROJECT_ROOT, "templates", "dashboard.html")


def _read_html() -> str:
    with open(DASHBOARD, encoding="utf-8") as handle:
        return handle.read()


def _ids(html: str):
    return re.findall(r'\bid="([^"]+)"', html)


def test_dashboard_has_no_duplicate_ids():
    """仪表盘内所有 id 必须唯一。"""
    ids = _ids(_read_html())
    seen = set()
    duplicates = []
    for value in ids:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)

    assert not duplicates, f"dashboard.html 存在重复 id：{duplicates}"


def test_dashboard_id_count_matches_unique_count():
    """总量与去重后数量必须一致（兜底上一条的宽松写法）。"""
    ids = _ids(_read_html())
    assert len(ids) == len(set(ids)), (
        f"共 {len(ids)} 个 id，去重后 {len(set(ids))} 个"
    )
