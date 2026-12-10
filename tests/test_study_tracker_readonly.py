"""
学习追踪器的只读契约回归测试

已实证的问题（src/study/study_tracker.py）：
  只读接口 get_today_hours() / get_today_minutes() 内部调用
  _check_new_day()，而后者在跨天时会执行 _update_streak()：
    - 把 streak_days 加 1 并改写 last_study_date（内存中）
    - 但并不落盘，于是每次请求在内存里再加一次
  结果：仅仅打开页面（GET /api/study/stats），连续打卡天数就被虚增。

契约：读取类方法不得修改 streak_days / last_study_date。

运行：
  python -m pytest tests/test_study_tracker_readonly.py -v
"""

import datetime
import json
import os
import shutil
import sys
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def tracker_file():
    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    path = os.path.join(tmp, "study_tracker.json")
    yesterday = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({
            "sessions": [],
            "today_start": None,
            "today_minutes": 0,
            "streak_days": 5,
            "last_study_date": yesterday,
            "last_active_time": datetime.datetime.now().isoformat(),
        }, handle)
    try:
        yield path
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@pytest.mark.parametrize("method", ["get_today_hours", "get_today_minutes", "get_stats"])
def test_read_methods_do_not_change_streak(tracker_file, method):
    """读取类方法不得改写连续天数或最后学习日期。"""
    from src.study.study_tracker import StudyTracker

    tracker = StudyTracker(data_file=tracker_file)
    before_streak = tracker.get_streak_days()
    before_date = tracker.data.get("last_study_date")

    getattr(tracker, method)()

    assert tracker.get_streak_days() == before_streak, (
        f"{method}() 修改了 streak_days（{before_streak} -> {tracker.get_streak_days()}）"
    )
    assert tracker.data.get("last_study_date") == before_date, (
        f"{method}() 修改了 last_study_date"
    )


def test_ending_a_session_still_updates_streak(tracker_file):
    """修复只读契约后，真正结束一次学习仍必须更新连续天数并落盘。"""
    from src.study.study_tracker import StudyTracker

    tracker = StudyTracker(data_file=tracker_file)
    assert tracker.start_session("数学") is True
    tracker.end_session("数学")

    assert tracker.get_streak_days() == 6, "昨天学过，今天再学应累加为 6"
    with open(tracker_file, encoding="utf-8") as handle:
        assert json.load(handle)["streak_days"] == 6, "连续天数必须落盘"
