"""
账号与登录

安全设计：
  - 密码用 PBKDF2-HMAC-SHA256 + 每用户随机盐，绝不明文或无盐哈希存储
  - Token 是 HMAC-SHA256 签名的 payload（非 JWT），签名绑定整段内容
  - 签名密钥优先取环境变量 SECRET_KEY；缺失时生成并持久化到 data/.signing_key
  - 所有比较都使用 secrets.compare_digest，避免时序侧信道
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from flask import g, jsonify, request

from studypal.storage import atomic_read_json, atomic_write_json
from studypal.storage.paths import data_path

USERS_FILE = data_path("users.json")

# ==================== 密码哈希 ====================

HASH_PREFIX = "pbkdf2_sha256"
HASH_ITERATIONS = 200_000
MIN_PASSWORD_LENGTH = 6


def hash_password(password: str) -> str:
    """生成加盐哈希，格式：pbkdf2_sha256$<迭代>$<盐>$<摘要>。"""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), HASH_ITERATIONS
    )
    return f"{HASH_PREFIX}${HASH_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """校验密码；使用定时安全比较。"""
    if not password or not stored or not isinstance(stored, str):
        return False
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != HASH_PREFIX:
        return False
    _, iterations, salt, expected = parts
    try:
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return secrets.compare_digest(digest.hex(), expected)


# ==================== Token ====================

TOKEN_TTL_SECONDS = 24 * 3600
_SIGNING_KEY_CACHE: Optional[bytes] = None


def signing_key() -> bytes:
    """获取签名密钥：环境变量优先，其次是持久化文件。"""
    global _SIGNING_KEY_CACHE
    if _SIGNING_KEY_CACHE is not None:
        return _SIGNING_KEY_CACHE

    import os

    env_secret = os.getenv("SECRET_KEY")
    if env_secret:
        _SIGNING_KEY_CACHE = env_secret.encode("utf-8")
        return _SIGNING_KEY_CACHE

    key_file: Path = data_path(".signing_key")
    if key_file.exists():
        raw = key_file.read_bytes().strip()
        if len(raw) == 32:
            _SIGNING_KEY_CACHE = raw
            return raw

    # 原子发布：先写临时文件，再 link 到目标（目标已存在则失败并改读）
    tmp = key_file.with_name(f".{key_file.name}.{secrets.token_hex(4)}.tmp")
    tmp.write_bytes(secrets.token_bytes(32))
    try:
        os.link(tmp, key_file)
    except FileExistsError:
        pass
    except OSError:
        # 不支持硬链接的文件系统：直接写入
        key_file.write_bytes(secrets.token_bytes(32))
    finally:
        tmp.unlink(missing_ok=True)

    raw = key_file.read_bytes().strip()
    _SIGNING_KEY_CACHE = raw
    return raw


def create_token(user_id: int, ttl: int = TOKEN_TTL_SECONDS) -> str:
    """签发 Token：``<签名>.<user_id>:<时间戳>:<随机数>``。"""
    payload = f"{user_id}:{int(time.time())}:{secrets.token_hex(8)}"
    signature = hmac.new(signing_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{signature}.{payload}"


def verify_token(token: str) -> Optional[int]:
    """校验 Token，成功返回 user_id，失败返回 None。"""
    if not token or not isinstance(token, str):
        return None
    signature, separator, payload = token.partition(".")
    if not separator or not signature or not payload:
        return None

    expected = hmac.new(signing_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not secrets.compare_digest(signature, expected):
        return None

    fields = payload.split(":")
    if len(fields) < 2:
        return None
    try:
        user_id = int(fields[0])
        issued_at = int(fields[1])
    except ValueError:
        return None
    if time.time() - issued_at > TOKEN_TTL_SECONDS:
        return None
    return user_id


# ==================== 账号服务 ====================


class AuthService:
    """基于 users.json 的账号服务。"""

    @staticmethod
    def load_users() -> Dict[str, Dict[str, Any]]:
        return atomic_read_json(USERS_FILE, {}) or {}

    @staticmethod
    def save_users(users: Dict[str, Dict[str, Any]]) -> None:
        atomic_write_json(USERS_FILE, users)

    @staticmethod
    def register(email: str, password: str, nickname: str = "") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        email = (email or "").lower().strip()
        if "@" not in email or "." not in email:
            return False, "邮箱格式不正确", None
        if len(password or "") < MIN_PASSWORD_LENGTH:
            return False, f"密码至少 {MIN_PASSWORD_LENGTH} 位", None

        users = AuthService.load_users()
        if email in users:
            return False, "该邮箱已注册", None

        user_id = max((u.get("id", 0) for u in users.values()), default=0) + 1
        user = {
            "id": user_id,
            "email": email,
            "password_hash": hash_password(password),
            "nickname": (nickname or email.split("@")[0])[:50],
            "grade_mode": "middle",
            "daily_goal_minutes": 60,
            "current_role_id": "xiaodou",
            "model_key": None,
            "custom_model": None,
            "created_at": datetime.now().isoformat(),
            "last_active": datetime.now().isoformat(),
            "is_admin": False,
        }
        users[email] = user
        AuthService.save_users(users)

        public = AuthService.public_user(user)
        public["token"] = create_token(user_id)
        return True, "注册成功", public

    @staticmethod
    def login(email: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        email = (email or "").lower().strip()
        users = AuthService.load_users()
        user = users.get(email)
        if not user or not verify_password(password, user.get("password_hash", "")):
            return False, "邮箱或密码错误", None

        user["last_active"] = datetime.now().isoformat()
        AuthService.save_users(users)

        public = AuthService.public_user(user)
        public["token"] = create_token(user["id"])
        return True, "登录成功", public

    @staticmethod
    def find_by_id(user_id: int) -> Optional[Dict[str, Any]]:
        for user in AuthService.load_users().values():
            if user.get("id") == user_id:
                return user
        return None

    @staticmethod
    def update_user(user_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """更新用户字段（白名单外与敏感字段一律忽略）。"""
        allowed = {
            "nickname", "grade_mode", "daily_goal_minutes", "current_role_id",
            "model_key", "custom_model",
        }
        users = AuthService.load_users()
        for user in users.values():
            if user.get("id") == user_id:
                for key, value in updates.items():
                    if key in allowed:
                        user[key] = value
                AuthService.save_users(users)
                return user
        return None

    @staticmethod
    def change_password(email: str, old_password: str, new_password: str) -> Tuple[bool, str]:
        if len(new_password or "") < MIN_PASSWORD_LENGTH:
            return False, f"新密码至少 {MIN_PASSWORD_LENGTH} 位"
        if old_password == new_password:
            return False, "新密码不能和旧密码相同"

        users = AuthService.load_users()
        user = users.get((email or "").lower().strip())
        if not user:
            return False, "用户不存在"
        if not verify_password(old_password, user.get("password_hash", "")):
            return False, "原密码不正确"

        user["password_hash"] = hash_password(new_password)
        AuthService.save_users(users)
        return True, "密码已修改"

    @staticmethod
    def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
        """去掉所有敏感字段后的用户信息。"""
        return {
            key: user.get(key)
            for key in (
                "id", "email", "nickname", "grade_mode", "daily_goal_minutes",
                "current_role_id", "created_at",
            )
        }


# ==================== 请求上下文 ====================


def current_user() -> Optional[Dict[str, Any]]:
    """当前请求的登录用户（未登录为 None）。"""
    return getattr(g, "current_user", None)


def _resolve_user() -> Optional[Dict[str, Any]]:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    user_id = verify_token(header[7:])
    return AuthService.find_by_id(user_id) if user_id else None


def login_required(view):
    """必须登录，否则 401。"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        user = _resolve_user()
        if not user:
            return jsonify({"success": False, "error": "请先登录"}), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapper


def optional_login(view):
    """登录可选：有合法 Token 就注入用户，否则为 None。"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        g.current_user = _resolve_user()
        return view(*args, **kwargs)

    return wrapper
