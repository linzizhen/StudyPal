"""
AI 调用失败时不留空会话的回归测试

已实证的问题（src/ai/ai_helper.py 的 ask）：
  当 current_conversation_id 为 None 且需要落库时，ask() 会先
  create_conversation()，再调用模型。模型调用抛异常时，这条刚建好的空会话
  既没有消息、也没有被删除，于是 ai_history.json 里堆满 messages 为空的
  "对话 N"。

契约：一次失败的 AI 调用不得在历史里新增会话。

运行：
  python -m pytest tests/test_ai_failure_cleanup.py -v
"""

import os
import shutil
import sys
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def ai_memory(tmp_path_factory=None):
    """指向项目内临时文件的 AIMemory 实例。"""
    from src.modules.ai_memory import AIMemory

    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    try:
        yield AIMemory(data_file=os.path.join(tmp, "ai_history.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_failed_call_does_not_create_conversation(ai_memory, monkeypatch):
    """模型调用失败后，历史里不得多出空会话。"""
    from src.ai.ai_helper import StudyPalAI

    ai = StudyPalAI(model_key="groq_llama")
    ai._ai_memory = ai_memory
    ai.current_conversation_id = None

    def _boom(messages):
        raise Exception("API_KEY_INVALID: 模拟密钥失效")

    monkeypatch.setattr(ai, "_call_openai_compatible", _boom)

    before = len(ai_memory.get_all_conversations())
    with pytest.raises(Exception):
        ai.ask("你好", save_to_history=True)
    after = len(ai_memory.get_all_conversations())

    assert after == before, (
        f"失败的调用新增了 {after - before} 条空会话"
    )


def test_successful_call_still_saves_conversation(ai_memory, monkeypatch):
    """成功调用仍必须落库（不能为了清理把正常历史也丢掉）。"""
    from src.ai.ai_helper import StudyPalAI

    ai = StudyPalAI(model_key="groq_llama")
    ai._ai_memory = ai_memory
    ai.current_conversation_id = None

    monkeypatch.setattr(ai, "_call_openai_compatible", lambda messages: "你好呀")

    result = ai.ask("在吗", save_to_history=True)

    conversations = ai_memory.get_all_conversations()
    assert len(conversations) == 1
    assert conversations[0]["message_count"] == 2
    assert result["conversation_id"] == conversations[0]["id"]
