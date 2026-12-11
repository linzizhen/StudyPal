"""
日记与情绪量表

量表是 **10 档**，全项目唯一定义在这里：接口校验、前端选择器、
统计口径都必须引用本模块，不允许各写一套。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from studypal.storage import JsonStore
from studypal.storage.paths import data_path

# level 越大表示心情越好；10 档覆盖从「难过」到「开心」
EMOTIONS: List[Dict[str, Any]] = [
    {"level": 1, "emoji": "😢", "label": "难过"},
    {"level": 2, "emoji": "😔", "label": "低落"},
    {"level": 3, "emoji": "😕", "label": "有点烦"},
    {"level": 4, "emoji": "😐", "label": "一般"},
    {"level": 5, "emoji": "😌", "label": "平静"},
    {"level": 6, "emoji": "🙂", "label": "还不错"},
    {"level": 7, "emoji": "😊", "label": "开心"},
    {"level": 8, "emoji": "😄", "label": "很高兴"},
    {"level": 9, "emoji": "🤩", "label": "超级棒"},
    {"level": 10, "emoji": "🥳", "label": "太开心啦"},
]

EMOTION_MIN_LEVEL = min(e["level"] for e in EMOTIONS)
EMOTION_MAX_LEVEL = max(e["level"] for e in EMOTIONS)

# 回顾页的粗筛分组：覆盖全部档位，不留死角
EMOTION_GROUPS: Dict[str, List[int]] = {
    "low": [1, 2, 3],
    "mid": [4, 5, 6],
    "high": [7, 8, 9, 10],
}


def emotion_label(level: Any) -> str:
    """把任意档位（含平均分、越界值）安全地转成中文标签。"""
    try:
        value = int(round(float(level)))
    except (TypeError, ValueError):
        return EMOTIONS[4]["label"]
    value = max(EMOTION_MIN_LEVEL, min(EMOTION_MAX_LEVEL, value))
    for emotion in EMOTIONS:
        if emotion["level"] == value:
            return emotion["label"]
    return EMOTIONS[4]["label"]


def resolve_filter(value: str) -> List[int]:
    """解析回顾页筛选值：分组键 / 中文标签 / 数字档位；无法识别返回空列表。"""
    text = (value or "").strip()
    if not text:
        return []
    if text in EMOTION_GROUPS:
        return list(EMOTION_GROUPS[text])
    if text.isdigit():
        level = int(text)
        return [level] if EMOTION_MIN_LEVEL <= level <= EMOTION_MAX_LEVEL else []
    return [e["level"] for e in EMOTIONS if e["label"] == text]


class DiaryService:
    """日记条目读写，落盘到 data/diary.json。"""

    def __init__(self, store: Optional[JsonStore] = None):
        self._store = store or JsonStore(data_path("diary.json"), {"entries": []})

    def entries(self, limit: int = 30) -> List[Dict[str, Any]]:
        return self._store.load().get("entries", [])[:limit]

    def today(self) -> Optional[Dict[str, Any]]:
        today = datetime.now().strftime("%Y-%m-%d")
        return next((e for e in self._store.load().get("entries", []) if e.get("date") == today), None)

    def add(
        self,
        emotion_level: int,
        biggest_event: str = "",
        study_feeling: str = "",
        words_to_buddy: str = "",
    ) -> Dict[str, Any]:
        """新增一条日记；调用方负责校验 emotion_level 的范围。"""
        entry = {
            "id": uuid.uuid4().hex[:12],
            "date": datetime.now().strftime("%Y-%m-%d"),
            "created_at": datetime.now().isoformat(),
            "emotion_level": emotion_level,
            "emotion_label": emotion_label(emotion_level),
            "biggest_event": (biggest_event or "")[:300],
            "study_feeling": (study_feeling or "")[:100],
            "words_to_buddy": (words_to_buddy or "")[:300],
        }

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data.setdefault("entries", []).insert(0, entry)
            return data

        self._store.update(mutate)
        return entry

    def delete(self, entry_id: str) -> bool:
        removed = {"ok": False}

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            before = len(data.get("entries", []))
            data["entries"] = [e for e in data.get("entries", []) if e.get("id") != entry_id]
            removed["ok"] = len(data["entries"]) < before
            return data

        self._store.update(mutate)
        return removed["ok"]

    def review(self, days: int = 30, emotion_filter: str = "") -> Dict[str, Any]:
        """回顾：按天数取条目，可按情绪筛选，并给出简单分析。"""
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        entries = [e for e in self._store.load().get("entries", []) if (e.get("date") or "") >= cutoff]

        levels = resolve_filter(emotion_filter)
        if levels:
            entries = [e for e in entries if e.get("emotion_level") in levels]

        if not entries:
            return {"entries": [], "summary": "这段时间还没有记录", "average_level": 0, "count": 0}

        average = sum(e.get("emotion_level", 0) for e in entries) / len(entries)
        return {
            "entries": entries,
            "summary": f"平均情绪指数 {average:.1f}/10，整体{emotion_label(average)}",
            "average_level": round(average, 1),
            "count": len(entries),
        }

    def curve(self, days: int = 7) -> Dict[str, Any]:
        """情绪曲线：每天一个点，没有记录的日期为 None。"""
        today = datetime.now()
        entries = self._store.load().get("entries", [])
        by_date = {}
        for entry in entries:
            by_date.setdefault(entry.get("date"), entry)

        dates, levels, labels = [], [], []
        for offset in range(days - 1, -1, -1):
            day = today - timedelta(days=offset)
            key = day.strftime("%Y-%m-%d")
            dates.append(day.strftime("%m/%d"))
            entry = by_date.get(key)
            levels.append(entry.get("emotion_level") if entry else None)
            labels.append(entry.get("emotion_label") if entry else None)

        return {"dates": dates, "levels": levels, "labels": labels}


_DIARY: Optional[DiaryService] = None


def get_diary() -> DiaryService:
    global _DIARY
    if _DIARY is None:
        _DIARY = DiaryService()
    return _DIARY
