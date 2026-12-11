"""
成就系统

每个成就由「条件类型 + 阈值」描述，解锁逻辑集中在一处，
便于条件统一校验与测试。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from studypal.storage import JsonStore
from studypal.storage.paths import data_path

# 条件类型必须是下面这些之一（测试会校验）
CONDITION_TYPES = ("sessions", "tasks", "streak", "diary", "chat")

ALL_ACHIEVEMENTS: List[Dict[str, Any]] = [
    {"id": "first_session", "name": "第一次专注", "icon": "🌱", "description": "完成第一次学习", "condition_type": "sessions", "condition_value": 1, "reward": 10},
    {"id": "ten_sessions", "name": "小有积累", "icon": "🌿", "description": "累计完成 10 次学习", "condition_type": "sessions", "condition_value": 10, "reward": 20},
    {"id": "hundred_sessions", "name": "百次专注", "icon": "🌳", "description": "累计完成 100 次学习", "condition_type": "sessions", "condition_value": 100, "reward": 100},
    {"id": "first_task", "name": "任务达人", "icon": "✅", "description": "完成第一个任务", "condition_type": "tasks", "condition_value": 1, "reward": 10},
    {"id": "twenty_tasks", "name": "清单收割机", "icon": "📋", "description": "累计完成 20 个任务", "condition_type": "tasks", "condition_value": 20, "reward": 40},
    {"id": "streak_3", "name": "坚持三天", "icon": "🔥", "description": "连续学习 3 天", "condition_type": "streak", "condition_value": 3, "reward": 15},
    {"id": "streak_7", "name": "一周不辍", "icon": "⭐", "description": "连续学习 7 天", "condition_type": "streak", "condition_value": 7, "reward": 30},
    {"id": "streak_30", "name": "月度坚持", "icon": "🏅", "description": "连续学习 30 天", "condition_type": "streak", "condition_value": 30, "reward": 120},
    {"id": "first_diary", "name": "心情记录者", "icon": "📔", "description": "写下第一篇日记", "condition_type": "diary", "condition_value": 1, "reward": 10},
    {"id": "ten_diaries", "name": "情绪观察家", "icon": "🔍", "description": "累计记录 10 篇日记", "condition_type": "diary", "condition_value": 10, "reward": 30},
    {"id": "first_chat", "name": "初次见面", "icon": "💬", "description": "第一次和搭子聊天", "condition_type": "chat", "condition_value": 1, "reward": 5},
    {"id": "fifty_chats", "name": "无话不谈", "icon": "🗣️", "description": "累计和搭子聊 50 次", "condition_type": "chat", "condition_value": 50, "reward": 50},
]


class AchievementService:
    """成就进度与解锁状态，落盘到 data/achievements.json。"""

    def __init__(self, store: Optional[JsonStore] = None):
        self._store = store or JsonStore(data_path("achievements.json"), {"unlocked": {}})

    def unlocked(self) -> Dict[str, str]:
        return self._store.load().get("unlocked", {})

    def list_all(self) -> List[Dict[str, Any]]:
        """返回全部成就并附带解锁状态。"""
        unlocked = self.unlocked()
        return [
            {**achievement, "unlocked": achievement["id"] in unlocked}
            for achievement in ALL_ACHIEVEMENTS
        ]

    def check_and_unlock(self, stats: Dict[str, int]) -> List[Dict[str, Any]]:
        """按统计数据检查并解锁成就，返回本次新解锁的列表。

        stats 形如 {"sessions": 3, "tasks": 1, "streak": 5, "diary": 2, "chat": 8}。
        """
        newly: List[Dict[str, Any]] = []

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            unlocked = data.setdefault("unlocked", {})
            for achievement in ALL_ACHIEVEMENTS:
                if achievement["id"] in unlocked:
                    continue
                if stats.get(achievement["condition_type"], 0) >= achievement["condition_value"]:
                    unlocked[achievement["id"]] = datetime.now().isoformat()
                    newly.append({**achievement, "unlocked": True})
            return data

        self._store.update(mutate)
        return newly

    def summary(self) -> Dict[str, Any]:
        items = self.list_all()
        return {
            "achievements": items,
            "total": len(items),
            "unlocked": sum(1 for a in items if a["unlocked"]),
        }


_ACHIEVEMENTS: Optional[AchievementService] = None


def get_achievements() -> AchievementService:
    global _ACHIEVEMENTS
    if _ACHIEVEMENTS is None:
        _ACHIEVEMENTS = AchievementService()
    return _ACHIEVEMENTS
