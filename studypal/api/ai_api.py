"""AI 接口：模型配置、对话历史、通用问答。"""

from flask import Blueprint, jsonify, request

from config import ai_config, models_config
from studypal.ai.client import (
    AIError,
    append_message,
    build_ai_for_user,
    delete_conversation,
    get_ai_history,
    new_conversation,
)
from studypal.auth import AuthService, current_user, login_required, optional_login

bp = Blueprint("ai_api", __name__, url_prefix="/api")


@bp.route("/models", methods=["GET"])
def list_models():
    """可用模型清单（不含任何密钥）。"""
    presets = models_config()
    return jsonify({
        "success": True,
        "default_key": ai_config.default_model_key,
        "models": [
            {"key": key, "name": cfg["name"], "provider": cfg.get("provider", "openai"), "model": cfg["model"]}
            for key, cfg in presets.items()
        ],
    })


@bp.route("/models/current", methods=["GET"])
@optional_login
def current_model():
    """当前用户使用的模型（未登录返回默认预设，绝不返回他人配置）。"""
    user = current_user()
    presets = models_config()

    custom = (user or {}).get("custom_model") or {}
    if custom.get("model"):
        return jsonify({
            "success": True, "mode": "custom",
            "model": {
                "name": custom.get("name", "自定义模型"),
                "base_url": custom.get("base_url", ""),
                "model": custom["model"],
                # 密钥只回传掩码
                "api_key": "****" if custom.get("api_key") else "",
            },
        })

    key = (user or {}).get("model_key") or ai_config.default_model_key
    preset = presets.get(key) or presets[ai_config.default_model_key]
    return jsonify({"success": True, "mode": "preset", "model_key": key,
                    "model": {"name": preset["name"], "model": preset["model"],
                              "provider": preset.get("provider", "openai")}})


@bp.route("/models/select", methods=["POST"])
@login_required
def select_model():
    """切换预设模型。"""
    data = request.get_json(silent=True) or {}
    key = data.get("model_key", "")
    if key not in models_config():
        return jsonify({"success": False, "error": "无效的模型"}), 400
    AuthService.update_user(current_user()["id"], {"model_key": key, "custom_model": None})
    return jsonify({"success": True, "model_key": key})


@bp.route("/models/custom", methods=["POST"])
@login_required
def save_custom_model():
    """保存自定义模型配置。"""
    data = request.get_json(silent=True) or {}
    base_url = (data.get("base_url") or "").strip().rstrip("/")
    model_name = (data.get("model") or "").strip()
    if not base_url or not model_name:
        return jsonify({"success": False, "error": "请填写 API 地址和模型名称"}), 400

    user = current_user()
    existing = (user.get("custom_model") or {}).get("api_key", "")
    api_key = (data.get("api_key") or "").strip() or existing
    if not api_key:
        return jsonify({"success": False, "error": "请填写 API Key"}), 400

    AuthService.update_user(user["id"], {
        "custom_model": {
            "name": (data.get("name") or "自定义模型")[:40],
            "base_url": base_url,
            "model": model_name,
            "api_key": api_key,
        },
        "model_key": None,
    })
    return jsonify({"success": True, "message": "自定义模型已保存"})


@bp.route("/models/test", methods=["POST"])
@login_required
def test_model():
    """用给定配置发一次最小请求测试连通性。"""
    data = request.get_json(silent=True) or {}
    user = current_user()
    custom = user.get("custom_model") or {}

    client = build_ai_for_user({
        "custom_model": {
            "base_url": (data.get("base_url") or custom.get("base_url") or "").strip(),
            "model": (data.get("model") or custom.get("model") or "").strip(),
            "api_key": (data.get("api_key") or custom.get("api_key") or "").strip(),
        }
    })
    try:
        client.complete([{"role": "user", "content": "你好"}])
    except AIError as exc:
        return jsonify({"success": False, "error": str(exc)}), 502
    return jsonify({"success": True, "message": "连接成功"})


@bp.route("/history", methods=["GET"])
def history():
    """对话历史列表。"""
    conversations = get_ai_history().load().get("conversations", [])
    return jsonify({"success": True, "conversations": conversations})


@bp.route("/history", methods=["POST"])
def create_history():
    """新建会话。"""
    return jsonify({"success": True, "conversation": new_conversation()})


@bp.route("/history/<conversation_id>", methods=["GET"])
def history_detail(conversation_id: str):
    conversations = get_ai_history().load().get("conversations", [])
    conversation = next((c for c in conversations if c["id"] == conversation_id), None)
    if not conversation:
        return jsonify({"success": False, "error": "对话不存在"}), 404
    return jsonify({"success": True, "conversation": conversation})


@bp.route("/history/<conversation_id>", methods=["DELETE"])
def history_delete(conversation_id: str):
    return jsonify({"success": delete_conversation(conversation_id)})


@bp.route("/ask", methods=["POST"])
@optional_login
def ask():
    """通用问答：保存到指定会话（可选）。"""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    conversation_id = data.get("conversation_id")
    if not question:
        return jsonify({"success": False, "error": "问题不能为空"}), 400

    try:
        ai = build_ai_for_user(current_user())
        answer = ai.complete([{"role": "user", "content": question}])
    except AIError as exc:
        return jsonify({"success": False, "error": str(exc)}), 502

    if conversation_id:
        append_message(conversation_id, "user", question)
        append_message(conversation_id, "assistant", answer)

    return jsonify({"success": True, "answer": answer, "conversation_id": conversation_id})
