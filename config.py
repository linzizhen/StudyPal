"""
StudyPal 全局配置

所有可调参数集中在此，支持环境变量覆盖（见 .env.example）。
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("STUDYPAL_DATA_DIR", BASE_DIR / "data"))


@dataclass(frozen=True)
class AppConfig:
    """应用级配置"""

    debug: bool = field(default_factory=lambda: os.getenv("FLASK_DEBUG", "false").lower() == "true")
    host: str = field(default_factory=lambda: os.getenv("HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "5000")))
    secret_key: Optional[str] = field(default_factory=lambda: os.getenv("SECRET_KEY"))
    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*"))
    data_dir: Path = field(default_factory=lambda: DATA_DIR)


@dataclass(frozen=True)
class AIConfig:
    """AI 服务配置"""

    default_model_key: str = field(default_factory=lambda: os.getenv("DEFAULT_MODEL_KEY", "groq_llama"))
    api_key: str = field(default_factory=lambda: os.getenv("AI_API_KEY", ""))
    timeout: int = field(default_factory=lambda: int(os.getenv("AI_TIMEOUT", "60")))
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )


app_config = AppConfig()
ai_config = AIConfig()


def models_config() -> Dict[str, Dict[str, Any]]:
    """预设模型清单。

    key 是稳定的模型标识，前端与用户档案都按 key 引用；
    base_url 指向 OpenAI 兼容接口，provider 为 ollama 时走 Ollama 原生协议。
    """
    ollama = ai_config.ollama_base_url
    return {
        "groq_llama": {
            "name": "Llama 3.3 70B（Groq）",
            "model": "llama-3.3-70b-versatile",
            "provider": "openai",
            "base_url": "https://api.groq.com/openai/v1",
        },
        "deepseek_chat": {
            "name": "DeepSeek Chat",
            "model": "deepseek-chat",
            "provider": "openai",
            "base_url": "https://api.deepseek.com/v1",
        },
        "deepseek_reasoner": {
            "name": "DeepSeek 推理模型",
            "model": "deepseek-reasoner",
            "provider": "openai",
            "base_url": "https://api.deepseek.com/v1",
        },
        "zhipu_glm_flash": {
            "name": "GLM-4-Flash（智谱，免费）",
            "model": "glm-4-flash",
            "provider": "openai",
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
        },
        "zhipu_glm4": {
            "name": "GLM-4（智谱）",
            "model": "glm-4",
            "provider": "openai",
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
        },
        "openrouter_free": {
            "name": "OpenRouter 免费模型",
            "model": "deepseek/deepseek-r1-0528-qwen3-8b:free",
            "provider": "openai",
            "base_url": "https://openrouter.ai/api/v1",
        },
        "ollama_qwen": {
            "name": "Qwen2.5 7B（本地 Ollama）",
            "model": "qwen2.5:7b",
            "provider": "ollama",
            "base_url": ollama,
        },
        "ollama_llama3": {
            "name": "Llama3 8B（本地 Ollama）",
            "model": "llama3:8b",
            "provider": "ollama",
            "base_url": ollama,
        },
    }


# ==================== 产品常量 ====================

APP_NAME = "StudyPal"
APP_VERSION = "4.0.0"

# 允许的搭子角色（与 studypal.buddy.roles 保持一致，测试会校验）
BUDDY_LEVELS = [
    {"level": 1, "name": "初级搭子", "min_days": 0, "unlock": "基础对话"},
    {"level": 2, "name": "成长搭子", "min_days": 7, "unlock": "记住更多细节"},
    {"level": 3, "name": "熟悉搭子", "min_days": 30, "unlock": "主动关心增强"},
    {"level": 4, "name": "默契搭子", "min_days": 60, "unlock": "情绪感知更强"},
    {"level": 5, "name": "灵魂搭子", "min_days": 100, "unlock": "专属称呼"},
]

GRADE_MODES = ("primary", "middle")
GRADE_LABELS = {"primary": "小学", "middle": "初中"}

SUBSCRIPTION_LIMITS = {"free": 100, "pro": 1000, "vip": 10000}

# 单次 AI 回复的最大字符数，避免超长内容撑爆界面
MAX_REPLY_CHARS = 4000
