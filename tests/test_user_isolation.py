"""
多用户隔离与隐私回归测试

已实证的问题（商业级部署下会泄露用户数据）：
  B1 routes/buddy.py 的 /api/buddy/quick-chat 与 /api/buddy/chat 没有
     @auth_optional，get_current_user() 永远返回 None，于是 quick-chat
     回退到 users.json 里的第一个用户，游客实际用的是别人的 AI 配置。
  B2 routes/ai_model.py 的 _get_or_create_guest_user() 在"未登录"时直接
     返回 users.json 的第一个用户，未登录保存模型配置会改写真实账号。

契约：
  - 带 @auth_optional 的端点必须能读到已登录用户，未登录时为 None
  - 未登录时不得读取或写入任何已有账号
  - 用户的 AI 配置接口必须需要登录

运行：
  python -m pytest tests/test_user_isolation.py -v
"""

import os
import shutil
import sys
import types
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.auth import auth as auth_module  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    """指向临时 users.json 的测试客户端。"""
    try:
        import flask_cors  # noqa: F401
    except ImportError:
        stub = types.ModuleType("flask_cors")
        stub.CORS = lambda app=None, **kw: (lambda f: f)
        sys.modules["flask_cors"] = stub

    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    users_file = os.path.join(tmp, "users.json")
    monkeypatch.setattr(auth_module, "USERS_FILE", users_file)

    # 预置一个真实用户，用来检测"是否被冒用"
    ok, _, user = auth_module.AuthService.register(
        "owner@test.local", "owner-password", "主人"
    )
    assert ok

    import app as mainapp

    mainapp.app.config["TESTING"] = True
    try:
        yield mainapp.app.test_client(), users_file, user
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _token_for(user):
    return auth_module._generate_token(user["id"])


# ==================== B1 认证装饰器必须生效 ====================


@pytest.mark.parametrize("path", ["/api/buddy/status", "/api/buddy/profile"])
def test_auth_optional_endpoints_see_logged_in_user(client, path):
    """带 @auth_optional 的端点，登录后必须能读到用户（g.current_user 非空）。"""
    flask_client, _, user = client
    resp = flask_client.get(path, headers={"Authorization": f"Bearer {_token_for(user)}"})
    assert resp.status_code == 200
    data = resp.get_json()
    # 未登录时 /status 会明确返回"请先登录"，登录后不应再出现
    assert "请先登录" not in str(data)


def test_anonymous_can_use_quick_chat_without_reading_accounts(client, monkeypatch):
    """未登录也能聊天，但不得读取任何已有账号的 AI 配置。"""
    from src.ai import ai_helper

    flask_client, users_file, user = client
    seen = {}

    class FakeAI:
        def __init__(self, model_key=None, custom_config=None):
            seen["model_key"] = model_key
            seen["custom_config"] = custom_config

        def ask(self, **kwargs):
            return {"answer": "你好呀"}

        def get_current_model_info(self):
            return {"name": "fake"}

    monkeypatch.setattr(ai_helper, "build_ai_from_user", lambda u: FakeAI(
        (u or {}).get("ai_model_key"), (u or {}).get("ai_custom_config")
    ))
    monkeypatch.setattr(ai_helper, "StudyPalAI", FakeAI)

    resp = flask_client.post("/api/buddy/quick-chat", json={
        "buddy_id": "xiaodou", "message": "你好"
    })

    assert resp.status_code == 200
    # 真实用户有 ai_model_key/ai_custom_config 的话不得被带进游客请求
    assert seen.get("custom_config") is None
    assert seen.get("model_key") is None, (
        f"游客请求读取到了账号的模型配置：{seen.get('model_key')}"
    )


# ==================== B2 未登录不得改写真实账号 ====================


def test_guest_model_save_does_not_modify_existing_user(client):
    """未登录保存模型配置时，不得改写已有账号。"""
    flask_client, users_file, user = client
    before = auth_module._load_users()["owner@test.local"].copy()

    resp = flask_client.post("/api/ai-model/preset", json={"model_key": "deepseek_chat"})

    after = auth_module._load_users()["owner@test.local"]
    assert resp.status_code in (200, 401, 403)
    assert after.get("ai_model_key") == before.get("ai_model_key"), (
        "未登录请求改写了真实账号的模型配置"
    )


@pytest.mark.parametrize("path", ["/api/ai-model/current", "/api/ai-model/presets"])
def test_model_read_endpoints_do_not_leak_account_config(client, path):
    """未登录读取模型配置时，不得返回任何账号的自定义配置。"""
    flask_client, users_file, _ = client
    users = auth_module._load_users()
    users["owner@test.local"]["ai_custom_config"] = {
        "name": "私有模型", "base_url": "https://private.example", "api_key": "sk-secret", "model": "m"
    }
    auth_module._save_users(users)

    resp = flask_client.get(path)
    body = resp.get_data(as_text=True)
    assert "private.example" not in body, f"{path} 泄露了账号的 API 地址"
    assert "sk-secret" not in body, f"{path} 泄露了账号的 API Key"
