"""
搭子的记忆

三层结构：
  profile  用户画像（名字、偏好等长期不变的事实）
  scenes   场景记忆（带日期、类型、标签、重要度的具体经历）
  notes    小习惯备注（情绪状态等短周期信息）

写入来源：对话结束后按规则抽取（见 extract_memories），
读取用途：拼进系统提示词，让搭子「记得」孩子说过的话。
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from studypal.storage import JsonStore
from studypal.storage.paths import data_path

# ==================== 记忆抽取规则 ====================
# 纯规则匹配：零成本、零延迟、行为可预测、可测试。

SUBJECT_KEYWORDS: Dict[str, List[str]] = {
    "语文": ["语文", "作文", "生字", "古诗", "课文", "阅读", "默写"],
    "数学": ["数学", "应用题", "口算", "几何", "方程", "计算题"],
    "英语": ["英语", "单词", "听力", "语法", "音标"],
    "物理": ["物理", "力学", "电路"],
    "化学": ["化学", "元素", "方程式"],
    "科学": ["科学", "实验", "观察"],
}

EVENT_KEYWORDS = ["考试", "测验", "小测", "期中", "期末", "竞赛", "作业", "成绩", "分数"]

NEGATIVE_EMOTIONS = [
    "难过", "伤心", "委屈", "烦", "生气", "害怕", "紧张", "焦虑", "崩溃",
    "不想学", "不想写", "讨厌", "累", "困", "压力大", "没考好", "考砸", "不会", "听不懂",
]
POSITIVE_EMOTIONS = ["开心", "高兴", "兴奋", "进步", "考好了", "学会了", "搞懂了", "有趣", "喜欢", "棒"]

GOAL_KEYWORDS = ["我要", "我想", "目标", "计划", "打算", "争取"]

# 纯寒暄不写入记忆，否则记忆库会被噪音淹没
SMALL_TALK = {"你好", "在吗", "嗯", "哦", "哈哈", "嗨", "hi", "hello", "谢谢", "好的"}

IMPORTANCE = {"emotion": 4, "event": 4, "subject": 3, "goal": 3}

_SCENE_TYPE = {"subject": "conversation", "event": "milestone", "goal": "conversation", "emotion": "emotion"}


def _is_small_talk(message: str) -> bool:
    """只有寒暄、没有信息量的消息。"""
    text = re.sub(r"[\s，。！？、,.!?~～]+", "", (message or "").lower())
    return not text or text in SMALL_TALK or len(text) <= 2


def extract_memories(message: str, reply: str = "") -> List[Dict[str, Any]]:
    """从一轮对话抽取值得记住的信息，返回结构化记忆列表。"""
    if not message or not isinstance(message, str) or _is_small_talk(message):
        return []

    text = message.strip()
    results: List[Dict[str, Any]] = []

    subjects = [s for s, words in SUBJECT_KEYWORDS.items() if any(w in text for w in words)]
    negative = [w for w in NEGATIVE_EMOTIONS if w in text]
    positive = [w for w in POSITIVE_EMOTIONS if w in text]
    events = [w for w in EVENT_KEYWORDS if w in text]
    goals = [w for w in GOAL_KEYWORDS if w in text]

    if negative or positive:
        feelings = negative or positive
        prefix = "孩子提到情绪" if negative else "孩子心情不错"
        results.append({
            "kind": "emotion",
            "summary": f"{prefix}：{'、'.join(feelings[:3])}",
            "details": text[:200],
            "tags": ["情绪"] + feelings[:3] + subjects,
            "importance": IMPORTANCE["emotion"],
            "feeling": feelings[0],
        })

    if events:
        summary = f"孩子提到{'、'.join(events[:2])}"
        if subjects:
            summary += f"（{'、'.join(subjects)}）"
        results.append({
            "kind": "event",
            "summary": summary,
            "details": text[:200],
            "tags": ["事件"] + events[:2] + subjects,
            "importance": IMPORTANCE["event"],
        })

    if subjects and not events:
        results.append({
            "kind": "subject",
            "summary": f"孩子聊到了{'、'.join(subjects)}",
            "details": text[:200],
            "tags": subjects,
            "importance": IMPORTANCE["subject"],
        })

    if goals and len(text) > 4:
        results.append({
            "kind": "goal",
            "summary": f"孩子表达了意愿：{text[:40]}",
            "details": text[:200],
            "tags": ["目标"] + subjects,
            "importance": IMPORTANCE["goal"],
        })

    return results


# ==================== 记忆存储 ====================


class BuddyMemory:
    """三层记忆，落盘到 data/buddy_memory.json。"""

    MAX_SCENES = 300

    def __init__(self, store: Optional[JsonStore] = None):
        self._store = store or JsonStore(
            data_path("buddy_memory.json"),
            {"profile": {}, "scenes": [], "notes": {}},
        )

    # ---------- 读取 ----------

    def load(self) -> Dict[str, Any]:
        data = self._store.load()
        data.setdefault("profile", {})
        data.setdefault("scenes", [])
        data.setdefault("notes", {})
        return data

    def stats(self) -> Dict[str, int]:
        data = self.load()
        return {
            "scenes": len(data["scenes"]),
            "notes": len(data["notes"]),
            "profile": len(data["profile"]),
        }

    def recent_scenes(self, days: int = 7) -> List[Dict[str, Any]]:
        from datetime import timedelta

        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        scenes = [s for s in self.load()["scenes"] if (s.get("date") or "") >= cutoff]
        return sorted(scenes, key=lambda s: s.get("date", ""), reverse=True)

    def search(self, keyword: str, limit: int = 10) -> List[Dict[str, Any]]:
        """按关键词在摘要、细节与标签中检索。"""
        keyword = (keyword or "").strip()
        if not keyword:
            return self.recent_scenes(7)[:limit]

        hits = []
        for scene in self.load()["scenes"]:
            haystack = " ".join([
                scene.get("summary", ""),
                scene.get("details", ""),
                " ".join(scene.get("tags", [])),
            ])
            if keyword in haystack:
                hits.append(scene)
        return hits[:limit]

    def build_context(self, limit: int = 5) -> str:
        """拼成提示词里的一段记忆上下文。"""
        data = self.load()
        lines = []

        profile = data.get("profile") or {}
        if profile:
            facts = "，".join(f"{k}：{v}" for k, v in list(profile.items())[:5])
            lines.append(f"关于孩子：{facts}")

        for note_key, note_value in list((data.get("notes") or {}).items())[:3]:
            lines.append(f"最近{note_key}：{note_value}")

        scenes = sorted(data["scenes"], key=lambda s: s.get("importance", 0), reverse=True)[:limit]
        for scene in scenes:
            lines.append(f"- {scene.get('date', '')} {scene.get('summary', '')}")

        return "\n".join(lines)

    # ---------- 写入 ----------

    def add_scene(
        self,
        summary: str,
        scene_type: str = "conversation",
        details: str = "",
        tags: Optional[List[str]] = None,
        importance: Optional[int] = None,
        feeling: str = "",
    ) -> str:
        """新增一条场景记忆，返回场景 id。"""
        scene_id = f"scene_{int(datetime.now().timestamp() * 1000)}_{len(summary) % 97}"

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data.setdefault("scenes", []).insert(0, {
                "id": scene_id,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "type": scene_type,
                "summary": (summary or "")[:200],
                "details": (details or "")[:300],
                "tags": list(tags or [])[:8],
                "importance": importance if importance is not None else 2,
                "feeling": feeling,
            })
            # 只保留最近的若干条，避免文件无限增长
            data["scenes"] = data["scenes"][: self.MAX_SCENES]
            return data

        self._store.update(mutate)
        return scene_id

    def set_note(self, key: str, value: str) -> None:
        """写入一条小习惯备注（如 recent_feeling）。"""

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data.setdefault("notes", {})[key] = value
            return data

        self._store.update(mutate)

    def set_profile(self, key: str, value: str) -> None:
        """写入用户画像字段。"""

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data.setdefault("profile", {})[key] = value
            return data

        self._store.update(mutate)


_MEMORY_INSTANCE: Optional[BuddyMemory] = None


def get_memory() -> BuddyMemory:
    """进程内单例。"""
    global _MEMORY_INSTANCE
    if _MEMORY_INSTANCE is None:
        _MEMORY_INSTANCE = BuddyMemory()
    return _MEMORY_INSTANCE


def record_memories(memory: BuddyMemory, message: str, reply: str = "") -> int:
    """抽取并写入记忆，返回写入条数。"""
    items = extract_memories(message, reply)
    for item in items:
        memory.add_scene(
            summary=item["summary"],
            scene_type=_SCENE_TYPE.get(item["kind"], "conversation"),
            details=item.get("details", ""),
            tags=item.get("tags", []),
            importance=item.get("importance"),
            feeling=item.get("feeling", ""),
        )
        if item["kind"] == "emotion":
            memory.set_note("情绪", item.get("feeling", "有波动"))
    return len(items)
