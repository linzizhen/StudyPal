"""
StudyPal 应用入口

启动：python app.py
测试：python -m pytest tests/ -q
"""

import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

from config import APP_NAME, APP_VERSION, app_config
from studypal.api import register_blueprints

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def create_app() -> Flask:
    """应用工厂：测试可以拿到互不干扰的独立实例。"""
    app = Flask(__name__)
    app.secret_key = app_config.secret_key or os.urandom(32)

    # 只对 API 开放跨域；凭证模式下不能用通配符来源
    origins = app_config.cors_origins
    CORS(app, resources={r"/api/*": {"origins": origins.split(",") if origins != "*" else "*"}})

    register_blueprints(app)
    _register_errors(app)
    return app


def _register_errors(app: Flask) -> None:
    """统一的错误响应：API 走 JSON，页面走 HTML。"""

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "资源不存在"}), 404
        # 未知页面交给单页应用的前端路由
        from flask import render_template

        return render_template("index.html"), 200

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify({"success": False, "error": "请求方法不被允许"}), 405

    @app.errorhandler(500)
    def server_error(error):
        app.logger.error("服务器错误：%s", error)
        return jsonify({"success": False, "error": "服务器内部错误"}), 500


app = create_app()


if __name__ == "__main__":
    logging.getLogger(__name__).info("=" * 46)
    logging.getLogger(__name__).info("%s v%s 启动中…", APP_NAME, APP_VERSION)
    logging.getLogger(__name__).info("访问地址：http://localhost:%s", app_config.port)
    logging.getLogger(__name__).info("=" * 46)
    app.run(debug=app_config.debug, host=app_config.host, port=app_config.port)
