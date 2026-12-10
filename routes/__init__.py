"""
StudyPal 路由模块
轻量版 - 不依赖 flask-sqlalchemy

作者：StudyPal
日期：2026-04-27
"""

from flask import Blueprint


def register_blueprints(app):
    """注册所有 Blueprint"""
    try:
        from routes.buddy import buddy_bp
        app.register_blueprint(buddy_bp)
    except Exception as e:
        print(f"buddy 路由注册失败: {e}")

    try:
        from routes.diary import diary_bp
        app.register_blueprint(diary_bp)
    except Exception as e:
        print(f"diary 路由注册失败: {e}")

    try:
        from routes.study import study_bp
        app.register_blueprint(study_bp)
    except Exception as e:
        print(f"study 路由注册失败: {e}")

    try:
        from routes.tasks import tasks_bp
        app.register_blueprint(tasks_bp)
    except Exception as e:
        print(f"tasks 路由注册失败: {e}")

    try:
        from routes.achievements import achievements_bp
        app.register_blueprint(achievements_bp)
    except Exception as e:
        print(f"achievements 路由注册失败: {e}")

    try:
        from routes.plans import plans_bp
        app.register_blueprint(plans_bp)
    except Exception as e:
        print(f"plans 路由注册失败: {e}")

    try:
        from routes.timeline import timeline_bp
        app.register_blueprint(timeline_bp)
    except Exception as e:
        print(f"timeline 路由注册失败: {e}")

    try:
        from routes.recommend import recommend_bp
        app.register_blueprint(recommend_bp)
    except Exception as e:
        print(f"recommend 路由注册失败: {e}")

    try:
        from routes.insights import insights_bp
        app.register_blueprint(insights_bp)
    except Exception as e:
        print(f"insights 路由注册失败: {e}")

    try:
        from routes.user import user_bp
        app.register_blueprint(user_bp)
    except Exception as e:
        print(f"user 路由注册失败: {e}")

    # 注意：routes/home.py 的 /api/home 与 /api/buddy/roles 分别与
    # routes/user.py、routes/buddy.py 重复注册。Flask 按注册顺序命中第一个，
    # 而 home.py 返回的是旧角色表（「学姐」「督学」），与 BUDDY_ROLES 不一致。
    # 因此这里不再注册 home 蓝图；home.py 保留仅为历史参考。
    # 见 tests/test_route_uniqueness.py。

    try:
        from routes.challenges import challenges_bp
        app.register_blueprint(challenges_bp)
    except Exception as e:
        print(f"challenges 路由注册失败: {e}")
