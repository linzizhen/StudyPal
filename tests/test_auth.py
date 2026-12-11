"""认证测试：密码哈希、Token 签名、接口权限。"""

import time

import pytest

from studypal.auth import AuthService, create_token, verify_token
from studypal.auth.service import hash_password, verify_password


# ==================== 密码 ====================


def test_password_is_salted():
    """同一密码两次哈希结果必须不同（说明有随机盐）。"""
    assert hash_password("123456") != hash_password("123456")


def test_password_roundtrip():
    stored = hash_password("my-secret")
    assert verify_password("my-secret", stored)
    assert not verify_password("wrong", stored)


def test_password_never_stored_in_plaintext(data_dir):
    ok, _, user = AuthService.register("kid@test.local", "plaintext-pw", "小同学")
    assert ok
    stored = AuthService.load_users()["kid@test.local"]["password_hash"]
    assert "plaintext-pw" not in stored
    assert stored.startswith("pbkdf2_sha256$")


# ==================== Token ====================


def test_token_roundtrip(data_dir):
    token = create_token(7)
    assert verify_token(token) == 7


def test_forged_token_rejected(data_dir):
    """没有签名、或改了 payload 的 Token 一律拒绝。"""
    token = create_token(7)
    signature, _, payload = token.partition(".")

    assert verify_token("deadbeef." + payload) is None
    assert verify_token(signature + "." + "999:" + payload.split(":")[1] + ":x") is None
    assert verify_token("garbage") is None
    assert verify_token("") is None


def test_expired_token_rejected(data_dir):
    from studypal.auth import service

    old = int(time.time()) - service.TOKEN_TTL_SECONDS - 10
    import hashlib
    import hmac

    payload = f"1:{old}:abc"
    signature = hmac.new(service.signing_key(), payload.encode(), hashlib.sha256).hexdigest()
    assert verify_token(f"{signature}.{payload}") is None


# ==================== 接口 ====================


def test_register_and_login(client):
    response = client.post("/api/auth/register", json={
        "email": "kid@test.local", "password": "pw123456", "nickname": "小同学"
    })
    assert response.status_code == 201
    assert response.get_json()["user"]["token"]

    assert client.post("/api/auth/login", json={
        "email": "kid@test.local", "password": "pw123456"
    }).status_code == 200
    assert client.post("/api/auth/login", json={
        "email": "kid@test.local", "password": "wrong"
    }).status_code == 401


def test_protected_endpoints_reject_anonymous(client):
    for path in ("/api/auth/me", "/api/models/select"):
        response = client.post(path, json={}) if path.endswith("select") else client.get(path)
        assert response.status_code == 401, path


def test_me_requires_valid_token(client):
    registered = client.post("/api/auth/register", json={
        "email": "kid@test.local", "password": "pw123456"
    }).get_json()
    token = registered["user"]["token"]

    ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200

    forged = client.get("/api/auth/me", headers={"Authorization": "Bearer fake.deadbeef"})
    assert forged.status_code == 401


def test_anonymous_request_does_not_read_other_account(client):
    """未登录请求不得拿到他人模型配置。"""
    registered = client.post("/api/auth/register", json={
        "email": "owner@test.local", "password": "pw123456"
    }).get_json()
    token = registered["user"]["token"]
    client.post("/api/models/custom", headers={"Authorization": f"Bearer {token}"}, json={
        "base_url": "https://private.example/v1", "model": "secret-model", "api_key": "sk-secret"
    })

    body = client.get("/api/models/current").get_data(as_text=True)
    assert "private.example" not in body
    assert "sk-secret" not in body
