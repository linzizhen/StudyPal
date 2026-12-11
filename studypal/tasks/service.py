"""待办任务服务，落盘到 data/tasks.json。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from studypal.storage import JsonStore
from studypal.storage.paths import data_path

STATUSES = ("pending", "completed")


class TaskService:
    """任务的增删改查与统计。"""

    def __init__(self, store: Optional[JsonStore] = None):
        self._store = store or JsonStore(data_path("tasks.json"), {"tasks": []})

    def all(self, status: str = "all") -> List[Dict[str, Any]]:
        tasks = self._store.load().get("tasks", [])
        if status in STATUSES:
            tasks = [t for t in tasks if t.get("status") == status]
        return tasks

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        return next((t for t in self.all() if t.get("id") == task_id), None)

    def add(self, title: str, description: str = "", deadline: str = "") -> Dict[str, Any]:
        task = {
            "id": uuid.uuid4().hex[:10],
            "title": title.strip()[:120],
            "description": (description or "").strip()[:500],
            "deadline": deadline or "",
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "completed_at": None,
        }

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            data.setdefault("tasks", []).insert(0, task)
            return data

        self._store.update(mutate)
        return task

    def update(self, task_id: str, **fields) -> Optional[Dict[str, Any]]:
        allowed = {"title", "description", "deadline", "status"}
        result: Dict[str, Any] = {"task": None}

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            for task in data.get("tasks", []):
                if task.get("id") != task_id:
                    continue
                for key, value in fields.items():
                    if key in allowed and value is not None:
                        task[key] = value
                result["task"] = task
                break
            return data

        self._store.update(mutate)
        return result["task"]

    def complete(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self.update(
            task_id, status="completed", completed_at=datetime.now().isoformat()
        )

    def delete(self, task_id: str) -> bool:
        deleted = {"ok": False}

        def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
            before = len(data.get("tasks", []))
            data["tasks"] = [t for t in data.get("tasks", []) if t.get("id") != task_id]
            deleted["ok"] = len(data["tasks"]) < before
            return data

        self._store.update(mutate)
        return deleted["ok"]

    def stats(self) -> Dict[str, Any]:
        tasks = self.all()
        completed = sum(1 for t in tasks if t.get("status") == "completed")
        pending = sum(1 for t in tasks if t.get("status") == "pending")
        total = len(tasks)
        return {
            "total": total,
            "completed": completed,
            "pending": pending,
            "completion_rate": round(completed / total * 100) if total else 0,
        }


_TASKS: Optional[TaskService] = None


def get_tasks() -> TaskService:
    global _TASKS
    if _TASKS is None:
        _TASKS = TaskService()
    return _TASKS
