"""搭子接口：角色、对话、记忆。"""

from flask import Blueprint, jsonify, request

from config import BUDDY_LEVELS
from studypal.ai.client import AIError, build_ai_for_user
from studypal.auth import current_user, optional_login
from studypal.buddy.memory import get_memory, record_memories
from studypal.buddy.persona import (
    BUDDY_ROLES,
    build_system_prompt,
    get_role,
    normalize_role_id,
)
from studypal.study.tracker import get_tracker

bp = Blueprint("buddy", __name__, url_prefix="/api/buddy")


def _level_info(days: int):
    """按连续天数计算搭子等级。"""
    current = BUDDY_LEVELS[0]
    for level in BUDDY_LEVELS:
        if days >= level["min_days"]:
            current = level
    nxt = next((l for l in BUDDY_LEVELS if l["level"] == current["level"] + 1), None)
    progress = 0 if not nxt else min(100, int(days / max(nxt["min_days"], 1) * 100))
    return {**current, "next_level": nxt["level"] if nxt else None,
            "next_threshold": nxt["min_days"] if nxt else None, "progress": progress}


@bp.route("/roles", methods=["GET"])
def roles():
    """所有可选角色（含当前角色）。"""
    user = current_user()
    current = normalize_role_id((user or {}).get("current_role_id"))
    return jsonify({
        "success": True,
        "current_role_id": current,
        "roles": [
            {
                "id": role["id"],
                "name": role["name"],
                "personality": role["personality"],
                "description": role["description"],
                "greeting": role["greeting"],
            }
            for role in BUDDY_ROLES.values()
        ],
    })


@bp.route("/role/switch", methods=["POST"])
@optional_login
def switch_role():
    """切换当前搭子角色。"""
    from studypal.auth import AuthService

    data = request.get_json(silent=True) or {}
    role_id = normalize_role_id(data.get("role_id"))
    user = current_user()
    if user:
        AuthService.update_user(user["id"], {"current_role_id": role_id})
    role = get_role(role_id)
    return jsonify({"success": True, "role": {"id": role["id"], "name": role["name"]}, "greeting": role["greeting"]})


@bp.route("/level", methods=["GET"])
def level():
    """搭子等级与亲密度进度（来自真实连续天数）。"""
    days = get_tracker().streak_days()
    return jsonify({"success": True, "level": _level_info(days)})


@bp.route("/chat", methods=["POST"])
@optional_login
def chat():
    """搭子对话：走完整人设 + 记忆上下文，并把值得记住的内容写入记忆。"""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"success": False, "error": "消息不能为空"}), 400

    role_id = normalize_role_id(data.get("buddy_id") or (current_user() or {}).get("current_role_id"))
    memory = get_memory()
    tracker = get_tracker()

    stats = tracker.stats()
    summary_parts = []
    if stats["streak_days"]:
        summary_parts.append(f"已连续学习 {stats['streak_days']} 天")
    if stats["today_minutes"]:
        summary_parts.append(f"今天学了 {stats['today_minutes']:.0f} 分钟")

    system_prompt = build_system_prompt(
        role_id=role_id,
        user_name=(current_user() or {}).get("nickname", ""),
        memory_context=memory.build_context(),
        study_summary="，".join(summary_parts),
    )

    try:
        ai = build_ai_for_user(current_user())
        reply = ai.complete([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ])
    except AIError as exc:
        return jsonify({"success": False, "error": str(exc)}), 502

    # 只有成功拿到回答后才写记忆，避免失败对话污染记忆库
    record_memories(memory, message, reply)

    role = get_role(role_id)
    return jsonify({
        "success": True,
        "reply": reply,
        "buddy_id": role["id"],
        "buddy_name": role["name"],
    })


@bp.route("/memory", methods=["GET"])
def memory_overview():
    """记忆概览，或按关键词搜索（?q=）。"""
    memory = get_memory()
    keyword = request.args.get("q", "").strip()
    if keyword:
        return jsonify({"success": True, "type": "search", "keyword": keyword,
                        "memories": memory.search(keyword)})
    return jsonify({"success": True, "type": "overview", "stats": memory.stats(),
                    "recent_scenes": memory.recent_scenes(7)})
