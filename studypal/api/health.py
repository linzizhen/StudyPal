"""健康检查。"""

from flask import Blueprint, jsonify

from config import APP_NAME, APP_VERSION

bp = Blueprint("health", __name__, url_prefix="/api")


@bp.route("/health", methods=["GET"])
def health():
    """存活探针：容器健康检查与部署验证都依赖它。"""
    return jsonify({"success": True, "status": "healthy", "app": APP_NAME, "version": APP_VERSION})
