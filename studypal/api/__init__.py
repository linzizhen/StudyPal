"""HTTP 接口：按领域拆分的 Blueprint。"""

from flask import Blueprint, Flask


def register_blueprints(app: Flask) -> None:
    """把所有领域蓝图注册到应用上。"""
    from studypal.api import (
        accounts,
        achievements_api,
        ai_api,
        buddy_api,
        diary_api,
        health,
        pages,
        study_api,
        tasks_api,
    )

    for module in (pages, health, accounts, buddy_api, ai_api, study_api,
                   diary_api, tasks_api, achievements_api):
        blueprint: Blueprint = module.bp
        app.register_blueprint(blueprint)
