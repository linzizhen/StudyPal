"""
学习追踪

记录学习时段并派生统计。读取类方法**不得修改持久化状态**：
连续打卡只在结束一次学习时更新并落盘。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from studypal.storage import JsonStore
from studypal.storage.paths import data_path

_DEFAULT = {
    "sessions": [],        # [{start, end, minutes, subject, date}]
    "active_start": None,  # 正在学习时的开始时间
    "streak_days": 0,
    "last_study_date": None,
}


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


class StudyTracker:
    """学习时段与统计。"""

    def __init__(self, store: Optional[JsonStore] = None):
        self._store = store or JsonStore(data_path("study_tracker.json"), _DEFAULT)

    def load(self) -> Dict[str, Any]:
        data = self._store.load()
        for key, value in _DEFAULT.items():
            data.setdefault(key, value)
        return data

    # ---------- 状态切换 ----------

    def is_studying(self) -> bool:
        return bool(self.load().get("active_start"))

    def start(self, subject: str = "学习") -> bool:
        """开始学习；已在进行中返回 False。"""
        if self.is_studying():
            return False

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data["active_start"] = datetime.now().isoformat()
            data["active_subject"] = subject
            return data

        self._store.update(mutate)
        return True

    def stop(self, subject: str = "学习") -> float:
        """结束学习，返回本次分钟数。

        连续打卡在这里更新：跨天重置为 1，昨天学过则 +1。
        """
        data = self.load()
        start = data.get("active_start")
        if not start:
            return 0.0

        start_at = datetime.fromisoformat(start)
        now = datetime.now()
        minutes = round((now - start_at).total_seconds() / 60, 2)

        def mutate(current: Dict[str, Any]) -> Dict[str, Any]:
            current["sessions"].insert(0, {
                "start": start,
                "end": now.isoformat(),
                "minutes": minutes,
                "subject": current.get("active_subject") or subject,
                "date": now.strftime("%Y-%m-%d"),
            })
            current["active_start"] = None
            current.pop("active_subject", None)
            current["streak_days"] = self._next_streak(current)
            current["last_study_date"] = _today()
            return current

        self._store.update(mutate)
        return minutes

    @staticmethod
    def _next_streak(data: Dict[str, Any]) -> int:
        """计算新的连续天数（纯函数，不改状态）。"""
        today = _today()
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        last = data.get("last_study_date")
        current = int(data.get("streak_days") or 0)

        if last == today:
            return max(current, 1)
        if last == yesterday:
            return current + 1
        return 1

    # ---------- 只读统计 ----------

    def sessions(self) -> List[Dict[str, Any]]:
        return self.load().get("sessions", [])

    def today_minutes(self) -> float:
        today = _today()
        return round(sum(s.get("minutes", 0) for s in self.sessions() if s.get("date") == today), 2)

    def week_minutes(self) -> float:
        now = datetime.now()
        week_start = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
        return round(sum(s.get("minutes", 0) for s in self.sessions() if (s.get("date") or "") >= week_start), 2)

    def streak_days(self) -> int:
        return int(self.load().get("streak_days") or 0)

    def continuous_minutes(self) -> float:
        start = self.load().get("active_start")
        if not start:
            return 0.0
        return round((datetime.now() - datetime.fromisoformat(start)).total_seconds() / 60, 2)

    def hours_since_last(self) -> Optional[float]:
        sessions = self.sessions()
        if not sessions:
            return None
        last_end = datetime.fromisoformat(sessions[0]["end"])
        return (datetime.now() - last_end).total_seconds() / 3600

    def stats(self) -> Dict[str, Any]:
        """给接口用的汇总（纯读取）。"""
        return {
            "is_studying": self.is_studying(),
            "today_minutes": self.today_minutes(),
            "today_hours": round(self.today_minutes() / 60, 2),
            "week_hours": round(self.week_minutes() / 60, 2),
            "streak_days": self.streak_days(),
            "total_sessions": len(self.sessions()),
            "continuous_minutes": self.continuous_minutes(),
        }


_TRACKER: Optional[StudyTracker] = None


def get_tracker() -> StudyTracker:
    global _TRACKER
    if _TRACKER is None:
        _TRACKER = StudyTracker()
    return _TRACKER
