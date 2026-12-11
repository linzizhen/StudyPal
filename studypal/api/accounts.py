"""账号接口：注册、登录、当前用户、改密。"""

from flask import Blueprint, jsonify, request

from studypal.auth import AuthService, current_user, login_required

bp = Blueprint("accounts", __name__, url_prefix="/api/auth")


@bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    ok, message, user = AuthService.register(
        data.get("email", ""), data.get("password", ""), data.get("nickname", "")
    )
    if not ok:
        return jsonify({"success": False, "error": message}), 400
    return jsonify({"success": True, "message": message, "user": user}), 201


@bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    ok, message, user = AuthService.login(data.get("email", ""), data.get("password", ""))
    if not ok:
        return jsonify({"success": False, "error": message}), 401
    return jsonify({"success": True, "message": message, "user": user})


@bp.route("/me", methods=["GET"])
@login_required
def me():
    return jsonify({"success": True, "user": AuthService.public_user(current_user())})


@bp.route("/me", methods=["PUT", "PATCH"])
@login_required
def update_me():
    data = request.get_json(silent=True) or {}
    updated = AuthService.update_user(current_user()["id"], data)
    if not updated:
        return jsonify({"success": False, "error": "更新失败"}), 400
    return jsonify({"success": True, "user": AuthService.public_user(updated)})


@bp.route("/password", methods=["POST"])
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    ok, message = AuthService.change_password(
        current_user()["email"], data.get("old_password", ""), data.get("new_password", "")
    )
    if not ok:
        return jsonify({"success": False, "error": message}), 400
    return jsonify({"success": True, "message": message})
