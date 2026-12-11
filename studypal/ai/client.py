"""
AI 客户端

两种 provider：
  openai  兼容接口（Groq / DeepSeek / 智谱 / OpenRouter / 自定义）
  ollama  本地 Ollama 原生接口

设计要点：
  - 错误带前缀（API_KEY_INVALID / AI_AUTH_403 / AI_RATE_LIMIT / ...），前端据此给不同提示
  - 调用失败不得在历史里留下空会话
  - 会话使用独立的 requests.Session 且 trust_env=False，避免系统代理干扰
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from config import MAX_REPLY_CHARS, ai_config, models_config
from studypal.storage import JsonStore
from studypal.storage.paths import data_path


class AIError(Exception):
    """带分类前缀的 AI 调用错误。"""


def _extract_error_detail(response: requests.Response) -> str:
    """尽量从响应里取出可读的错误说明。"""
    try:
        payload = response.json()
    except ValueError:
        return (response.text or "")[:200]
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("code") or "")[:200]
        if isinstance(error, str):
            return error[:200]
        return str(payload.get("message") or "")[:200]
    return str(payload)[:200]


class AIClient:
    """一次性的 AI 调用封装（不持有请求级状态）。"""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        provider: str = "openai",
        timeout: Optional[int] = None,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.model = model
        self.api_key = api_key
        self.provider = provider
        self.timeout = timeout or ai_config.timeout

    # ---------- 传输 ----------

    def _post(self, url: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        session = requests.Session()
        session.trust_env = False  # 忽略系统代理设置
        try:
            response = session.post(url, json=payload, headers=headers, timeout=self.timeout)
        except requests.exceptions.Timeout as exc:
            raise AIError(f"AI_TIMEOUT: 请求超时（{self.timeout} 秒）") from exc
        except requests.exceptions.RequestException as exc:
            raise AIError(f"AI_NETWORK: 无法连接 AI 服务（{self.base_url}）：{exc}") from exc

        if response.status_code == 200:
            return response.json()

        detail = _extract_error_detail(response)
        code = response.status_code
        if code == 401:
            raise AIError(f"API_KEY_INVALID: API Key 无效或已过期。详情：{detail}")
        if code == 403:
            raise AIError(f"AI_AUTH_403: 没有访问权限（密钥错误 / 模型未开通 / 额度用尽）。详情：{detail}")
        if code == 404:
            raise AIError(f"AI_NOT_FOUND: API 地址或模型不存在，请检查配置。当前地址：{url}")
        if code == 429:
            raise AIError(f"AI_RATE_LIMIT: 请求过于频繁，请稍后再试。详情：{detail}")
        if code >= 500:
            raise AIError(f"AI_SERVER_ERROR: AI 服务端异常（HTTP {code}）。详情：{detail}")
        raise AIError(f"AI_ERROR: 调用失败（HTTP {code}）：{detail}")

    # ---------- 对外 ----------

    def complete(self, messages: List[Dict[str, str]]) -> str:
        """发送消息列表，返回纯文本回答。"""
        if self.provider == "ollama":
            data = self._post(
                f"{self.base_url}/api/chat",
                {"model": self.model, "messages": messages, "stream": False},
                {"Content-Type": "application/json"},
            )
            content = (data.get("message") or {}).get("content", "")
        else:
            if not self.api_key:
                raise AIError("API_KEY_MISSING: 未配置 API Key，请到设置里填写")
            data = self._post(
                f"{self.base_url}/chat/completions",
                {"model": self.model, "messages": messages, "stream": False},
                {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
            )
            choices = data.get("choices") or []
            content = ((choices[0] if choices else {}).get("message") or {}).get("content", "")

        return (content or "").strip()[:MAX_REPLY_CHARS]


def build_ai_for_user(user: Optional[Dict[str, Any]]) -> AIClient:
    """按用户保存的模型配置构造客户端。

    优先级：自定义模型 > 预设模型 key > 环境默认。
    未登录（user 为 None）时只使用环境默认，绝不读取其它账号的配置。
    """
    presets = models_config()

    if user:
        custom = user.get("custom_model") or {}
        if custom.get("base_url") and custom.get("model"):
            return AIClient(
                base_url=custom["base_url"],
                model=custom["model"],
                api_key=custom.get("api_key", ""),
                provider=custom.get("provider", "openai"),
            )

        key = user.get("model_key")
        if key and key in presets:
            preset = presets[key]
            return AIClient(
                base_url=preset["base_url"],
                model=preset["model"],
                api_key=ai_config.api_key,
                provider=preset.get("provider", "openai"),
            )

    default_key = ai_config.default_model_key
    preset = presets.get(default_key) or next(iter(presets.values()))
    return AIClient(
        base_url=preset["base_url"],
        model=preset["model"],
        api_key=ai_config.api_key,
        provider=preset.get("provider", "openai"),
    )


# ==================== 对话历史 ====================

_HISTORY_STORE = JsonStore(data_path("ai_history.json"), {"conversations": []})


def get_ai_history() -> JsonStore:
    """对话历史存储（供接口层使用）。"""
    return _HISTORY_STORE


def new_conversation(title: str = "") -> Dict[str, Any]:
    """新建一条会话。"""
    conversation = {
        "id": uuid.uuid4().hex[:12],
        "title": title[:40] or "新对话",
        "created_at": datetime.now().isoformat(),
        "messages": [],
    }

    def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
        data.setdefault("conversations", []).insert(0, conversation)
        return data

    _HISTORY_STORE.update(mutate)
    return conversation


def append_message(conversation_id: str, role: str, content: str) -> None:
    """向会话追加一条消息。"""

    def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
        for conversation in data.get("conversations", []):
            if conversation.get("id") == conversation_id:
                conversation["messages"].append({
                    "role": role,
                    "content": content,
                    "at": datetime.now().isoformat(),
                })
                if len(conversation["messages"]) == 1 and role == "user":
                    conversation["title"] = content[:40]
                break
        return data

    _HISTORY_STORE.update(mutate)


def delete_conversation(conversation_id: str) -> bool:
    """删除会话；不存在返回 False。"""
    removed = {"ok": False}

    def mutate(data: Dict[str, Any]) -> Dict[str, Any]:
        before = len(data.get("conversations", []))
        data["conversations"] = [
            c for c in data.get("conversations", []) if c.get("id") != conversation_id
        ]
        removed["ok"] = len(data["conversations"]) < before
        return data

    _HISTORY_STORE.update(mutate)
    return removed["ok"]
