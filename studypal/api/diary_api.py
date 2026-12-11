"""日记接口。"""

from flask import Blueprint, jsonify, request

from studypal.diary import (
    EMOTION_MAX_LEVEL,
    EMOTION_MIN_LEVEL,
    EMOTIONS,
    emotion_label,
    get_diary,
)

bp = Blueprint("diary_api", __name__, url_prefix="/api/diary")


@bp.route("/emotions", methods=["GET"])
def emotions():
    """情绪量表定义（前端据此渲染选择器，避免两边各写一套）。"""
    return jsonify({
        "success": True,
        "emotions": EMOTIONS,
        "min_level": EMOTION_MIN_LEVEL,
        "max_level": EMOTION_MAX_LEVEL,
    })


@bp.route("", methods=["GET"])
def list_entries():
    limit = request.args.get("limit", 30, type=int)
    return jsonify({"success": True, "entries": get_diary().entries(limit)})


@bp.route("/today", methods=["GET"])
def today():
    return jsonify({"success": True, "entry": get_diary().today()})


@bp.route("", methods=["POST"])
def create_entry():
    data = request.get_json(silent=True) or {}
    level = data.get("emotion_level")

    if not isinstance(level, int) or not (EMOTION_MIN_LEVEL <= level <= EMOTION_MAX_LEVEL):
        return jsonify({
            "success": False,
            "error": f"情绪等级必须是 {EMOTION_MIN_LEVEL} 到 {EMOTION_MAX_LEVEL} 之间的整数",
        }), 400

    entry = get_diary().add(
        emotion_level=level,
        biggest_event=data.get("biggest_event", ""),
        study_feeling=data.get("study_feeling", ""),
        words_to_buddy=data.get("words_to_buddy", ""),
    )

    response = {"success": True, "entry": entry}
    # 情绪很低时，顺带给出搭子的一句安慰
    if level <= 3:
        response["buddy_caring"] = f"我看到了，你今天心情是「{emotion_label(level)}」。我在呢，慢慢来。"
    return jsonify(response)


@bp.route("/<entry_id>", methods=["DELETE"])
def delete_entry(entry_id: str):
    if get_diary().delete(entry_id):
        return jsonify({"success": True, "message": "已删除"})
    return jsonify({"success": False, "error": "日记不存在"}), 404


@bp.route("/review", methods=["GET"])
def review():
    days = request.args.get("days", 30, type=int)
    emotion = request.args.get("emotion", "")
    return jsonify({"success": True, **get_diary().review(days, emotion)})


@bp.route("/curve", methods=["GET"])
def curve():
    days = request.args.get("days", 7, type=int)
    return jsonify({"success": True, "curve": get_diary().curve(days)})
