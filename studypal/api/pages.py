"""页面路由：单页应用的所有页面都交给同一个模板。"""

from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)

# 前端用 hash 切换区块，这些路径都渲染同一个 SPA 外壳
SPA_ROUTES = (
    "/",
    "/dashboard",
    "/buddy",
    "/study",
    "/diary",
    "/tasks",
    "/achievements",
    "/settings",
)


@bp.route("/")
@bp.route("/<page>")
def index(page: str = ""):
    """渲染单页应用；未知页面也交给前端路由处理。"""
    return render_template("index.html")


@bp.route("/login")
def login_page():
    return render_template("auth/login.html")


@bp.route("/register")
def register_page():
    return render_template("auth/register.html")
