"""领域模块测试：学习追踪、日记、任务、成就、记忆。"""

import datetime
import json

import pytest

from studypal.buddy.memory import BuddyMemory, extract_memories, record_memories
from studypal.achievements import AchievementService
from studypal.diary import (
    EMOTION_MAX_LEVEL,
    EMOTION_MIN_LEVEL,
    DiaryService,
    emotion_label,
    resolve_filter,
)
from studypal.storage import JsonStore
from studypal.study import StudyTracker
from studypal.tasks import TaskService


# ==================== 学习追踪 ====================


def test_study_start_stop_records_session(tmp_path):
    tracker = StudyTracker(JsonStore(tmp_path / "study.json", {}))
    assert tracker.start("数学") is True
    assert tracker.is_studying() is True
    assert tracker.start("数学") is False  # 不能重复开始

    tracker.stop("数学")
    assert tracker.is_studying() is False
    assert tracker.stats()["total_sessions"] == 1


def test_read_methods_do_not_change_streak(tmp_path):
    """只读方法不得修改连续打卡（历史 bug：读取时 +1）。"""
    path = tmp_path / "study.json"
    yesterday = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    path.write_text(json.dumps({
        "sessions": [], "active_start": None,
        "streak_days": 5, "last_study_date": yesterday,
    }), encoding="utf-8")

    tracker = StudyTracker(JsonStore(path, {}))
    before = tracker.streak_days()
    tracker.stats()
    tracker.today_minutes()
    assert tracker.streak_days() == before


def test_streak_increments_on_consecutive_day(tmp_path):
    path = tmp_path / "study.json"
    yesterday = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    path.write_text(json.dumps({
        "sessions": [], "active_start": None,
        "streak_days": 5, "last_study_date": yesterday,
    }), encoding="utf-8")

    tracker = StudyTracker(JsonStore(path, {}))
    tracker.start()
    tracker.stop()
    assert tracker.streak_days() == 6


# ==================== 日记 ====================


def test_emotion_scale_is_ten_levels():
    assert EMOTION_MIN_LEVEL == 1
    assert EMOTION_MAX_LEVEL == 10


def test_emotion_label_is_safe_for_any_input():
    """任意输入（含越界值与 None）都不能抛异常。"""
    for value in (-5, 0, 11, 999, None, "abc", 6.4):
        assert isinstance(emotion_label(value), str)


def test_emotion_filter_covers_whole_scale():
    covered = set()
    for levels in ("low", "mid", "high"):
        covered |= set(resolve_filter(levels))
    assert covered == set(range(EMOTION_MIN_LEVEL, EMOTION_MAX_LEVEL + 1))


def test_diary_review_filter_by_label(tmp_path):
    diary = DiaryService(JsonStore(tmp_path / "diary.json", {"entries": []}))
    for level in range(1, 11):
        diary.add(emotion_level=level, biggest_event=f"level-{level}")

    result = diary.review(days=1, emotion_filter="high")
    assert result["count"] == 4
    assert all(e["emotion_level"] >= 7 for e in result["entries"])


def test_diary_delete(tmp_path):
    diary = DiaryService(JsonStore(tmp_path / "diary.json", {"entries": []}))
    entry = diary.add(emotion_level=6)
    assert diary.delete(entry["id"]) is True
    assert diary.delete(entry["id"]) is False


# ==================== 任务 ====================


def test_task_lifecycle_and_stats(tmp_path):
    tasks = TaskService(JsonStore(tmp_path / "tasks.json", {"tasks": []}))
    task = tasks.add("背单词")
    tasks.add("做口算")

    tasks.complete(task["id"])
    stats = tasks.stats()
    assert stats["total"] == 2
    assert stats["completed"] == 1
    assert stats["completion_rate"] == 50


# ==================== 成就 ====================


def test_achievement_unlocks_by_condition(tmp_path):
    service = AchievementService(JsonStore(tmp_path / "ach.json", {"unlocked": {}}))
    newly = service.check_and_unlock({"sessions": 1, "tasks": 0, "streak": 0, "diary": 0, "chat": 0})
    assert [a["id"] for a in newly] == ["first_session"]

    # 重复检查不会重复解锁
    assert service.check_and_unlock({"sessions": 1}) == []


# ==================== 记忆 ====================


def test_small_talk_is_not_remembered():
    assert extract_memories("你好") == []
    assert extract_memories("嗯嗯") == []


def test_meaningful_message_is_remembered():
    items = extract_memories("今天数学考试没考好，有点难过")
    kinds = {item["kind"] for item in items}
    assert "emotion" in kinds
    assert "event" in kinds


def test_memory_persists_and_searches(tmp_path):
    memory = BuddyMemory(JsonStore(tmp_path / "memory.json", {}))
    record_memories(memory, "英语单词好难，我有点焦虑")

    assert memory.stats()["scenes"] >= 1
    assert memory.search("英语")
    reloaded = BuddyMemory(JsonStore(tmp_path / "memory.json", {}))
    assert reloaded.stats()["scenes"] == memory.stats()["scenes"]
