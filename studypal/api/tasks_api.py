"""待办任务接口。"""

from flask import Blueprint, jsonify, request

from studypal.tasks import get_tasks

bp = Blueprint("tasks_api", __name__, url_prefix="/api/tasks")


@bp.route("", methods=["GET"])
def list_tasks():
    status = request.args.get("status", "all")
    return jsonify({"success": True, "tasks": get_tasks().all(status)})


@bp.route("", methods=["POST"])
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"success": False, "error": "任务标题不能为空"}), 400
    task = get_tasks().add(title, data.get("description", ""), data.get("deadline", ""))
    return jsonify({"success": True, "task": task}), 201


@bp.route("/<task_id>", methods=["PUT"])
def update_task(task_id: str):
    data = request.get_json(silent=True) or {}
    task = get_tasks().update(task_id, **data)
    if not task:
        return jsonify({"success": False, "error": "任务不存在"}), 404
    return jsonify({"success": True, "task": task})


@bp.route("/<task_id>/complete", methods=["POST"])
def complete_task(task_id: str):
    task = get_tasks().complete(task_id)
    if not task:
        return jsonify({"success": False, "error": "任务不存在"}), 404
    return jsonify({"success": True, "task": task, "stats": get_tasks().stats()})


@bp.route("/<task_id>", methods=["DELETE"])
def delete_task(task_id: str):
    if not get_tasks().delete(task_id):
        return jsonify({"success": False, "error": "任务不存在"}), 404
    return jsonify({"success": True})


@bp.route("/stats", methods=["GET"])
def task_stats():
    return jsonify({"success": True, "stats": get_tasks().stats()})
