"""成就接口。"""

from flask import Blueprint, jsonify

from studypal.achievements import get_achievements
from studypal.diary import get_diary
from studypal.study.tracker import get_tracker
from studypal.tasks import get_tasks

bp = Blueprint("achievements_api", __name__, url_prefix="/api/achievements")


@bp.route("", methods=["GET"])
def list_achievements():
    """成就列表；按当前真实数据顺带检查一次解锁。"""
    stats = {
        "sessions": get_tracker().stats()["total_sessions"],
        "tasks": get_tasks().stats()["completed"],
        "streak": get_tracker().streak_days(),
        "diary": len(get_diary().entries(limit=10_000)),
    }
    service = get_achievements()
    newly = service.check_and_unlock(stats)
    payload = service.summary()
    payload["newly_unlocked"] = newly
    return jsonify({"success": True, **payload})
