"""AI 调用：多 provider、错误分层、对话历史。"""

from studypal.ai.client import AIClient, AIError, build_ai_for_user, get_ai_history

__all__ = ["AIClient", "AIError", "build_ai_for_user", "get_ai_history"]
