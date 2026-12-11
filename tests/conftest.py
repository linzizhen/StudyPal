"""
测试共享夹具

关键点：每个测试用独立的临时数据目录，绝不碰仓库里真实的 data/。
做法是把 STUDYPal 的数据目录常量指向 pytest 的临时目录。
"""

import importlib
import os
import sys

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    """把 data 目录指向临时目录，并重置所有单例。"""
    import config
    import studypal.auth.service as auth_service
    import studypal.buddy.memory as memory_module
    import studypal.diary.service as diary_service
    import studypal.study.tracker as tracker_module
    import studypal.tasks.service as tasks_service
    import studypal.achievements.service as achievements_service
    import studypal.ai.client as ai_client
    import studypal.storage.paths as paths

    path = tmp_path / "data"
    path.mkdir()

    monkeypatch.setattr(config, "DATA_DIR", path)
    monkeypatch.setattr(paths, "DATA_DIR", path)
    monkeypatch.setattr(auth_service, "USERS_FILE", path / "users.json")

    # 单例全部重置，避免上一个测试的数据串到下一个
    monkeypatch.setattr(tracker_module, "_TRACKER", None)
    monkeypatch.setattr(diary_service, "_DIARY", None)
    monkeypatch.setattr(tasks_service, "_TASKS", None)
    monkeypatch.setattr(achievements_service, "_ACHIEVEMENTS", None)
    monkeypatch.setattr(memory_module, "_MEMORY_INSTANCE", None)

    # 签名密钥缓存也清掉，确保每个测试用自己的密钥文件
    monkeypatch.setattr(auth_service, "_SIGNING_KEY_CACHE", None)
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")

    yield path


@pytest.fixture()
def client(data_dir):
    """带独立数据目录的 Flask 测试客户端。"""
    import app as main_app

    main_app.app.config["TESTING"] = True
    return main_app.app.test_client()
