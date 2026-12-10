"""
搭子关心与成就触发的边界用例回归测试

已实证的两个缺陷：
  B1 POST /api/buddy/achievement 不带 sub_key 时 500
     routes/buddy.py 以 sub_key=None 调用 caring.trigger_achievement，
     caring_engine._get_random_message 在 sub_key 为假值时落入
     random.choice(templates) 分支，而 achievement_celebration 的模板是
     dict（键为 streak_3 / task_done 等），random.choice 对 dict 取
     seq[3] 抛 KeyError: 3。

  B2 overwork（过度学习提醒）没有冷却
     check_all 调 _check_cooldown("overwork")，但 CARING_TYPES 里没有
     overwork 条目，_check_cooldown 对未知类型恒返回 True，
     于是每次请求都会重复推送同一条提醒。

运行：
  python -m pytest tests/test_caring_edge_cases.py -v
"""

import os
import shutil
import sys
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def state_path():
    """项目内临时状态文件路径（沙箱禁止写系统临时目录）。"""
    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    try:
        yield os.path.join(tmp, "caring_state.json")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def caring_engine(state_path, monkeypatch):
    """使用临时状态文件的 CaringEngine。"""
    import config
    import src.buddy.caring_engine as caring_module

    monkeypatch.setattr(config, "CARING_STATE_FILE", state_path)
    monkeypatch.setattr(caring_module, "CARING_STATE_FILE", state_path)
    return caring_module.CaringEngine()


# ==================== B1 成就触发缺省 sub_key ====================


def test_trigger_achievement_without_sub_key_returns_message(caring_engine):
    """不带 sub_key 时必须返回一条默认庆祝文案，而不是抛异常。"""
    event = caring_engine.trigger_achievement("milestone")

    assert event is not None
    assert isinstance(event.message, str) and event.message


def test_trigger_achievement_with_unknown_sub_key_returns_message(caring_engine):
    """sub_key 不在模板表里时也必须安全兜底。"""
    event = caring_engine.trigger_achievement("milestone", sub_key="not_a_real_key")

    assert event is not None
    assert isinstance(event.message, str) and event.message


# ==================== B2 overwork 冷却 ====================


def test_overwork_is_a_known_caring_type():
    """overwork 必须登记在 CARING_TYPES，否则冷却机制对它无效。"""
    from src.buddy.caring_engine import CaringEngine

    assert "overwork" in CaringEngine.CARING_TYPES


def test_overwork_cooldown_blocks_repeat(caring_engine):
    """触发过一次过度学习提醒后，冷却期内不得再次触发。"""
    caring_engine._set_cooldown("overwork")
    assert caring_engine._check_cooldown("overwork") is False


def test_overwork_check_all_does_not_repeat(caring_engine, monkeypatch):
    """连续两次 check_all，第二次不得再产出过度学习事件。"""
    monkeypatch.setattr(caring_engine, "_check_overwork", _always_overwork_event)

    first = [e for e in caring_engine.check_all() if e.type == "overwork"]
    second = [e for e in caring_engine.check_all() if e.type == "overwork"]

    assert len(first) == 1, "第一次应触发过度学习提醒"
    assert second == [], "冷却期内不应重复触发过度学习提醒"


def _always_overwork_event():
    from src.buddy.caring_engine import CaringEvent

    return CaringEvent("overwork", "今天学太久啦，歇一会儿吧", "normal")
