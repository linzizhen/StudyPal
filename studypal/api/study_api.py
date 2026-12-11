"""学习接口：开始 / 结束 / 统计。"""

from flask import Blueprint, jsonify, request

from studypal.study.tracker import get_tracker

bp = Blueprint("study_api", __name__, url_prefix="/api/study")


@bp.route("/start", methods=["POST"])
def start():
    """开始一次学习；已在进行中返回 success=False。"""
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "学习").strip()
    tracker = get_tracker()
    if not tracker.start(subject):
        return jsonify({"success": False, "message": "已经在学习中啦", "is_studying": True})
    return jsonify({"success": True, "message": f"开始学习 {subject}", "is_studying": True})


@bp.route("/stop", methods=["POST"])
def stop():
    """结束学习，返回本次时长（分钟）。"""
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "学习").strip()
    minutes = get_tracker().stop(subject)
    return jsonify({
        "success": True,
        "minutes": round(minutes, 1),
        "message": f"学习了 {int(minutes)} 分钟",
        "stats": get_tracker().stats(),
    })


@bp.route("/stats", methods=["GET"])
def stats():
    """学习统计（纯读取，不改变任何状态）。"""
    return jsonify({"success": True, "stats": get_tracker().stats()})
