"""
日记回顾筛选的回归测试

已实证的问题（routes/diary.py 的 /api/diary/review）：
  情绪筛选仍按旧的 5 档写死：
      {'happy': [4, 5], 'neutral': [3], 'sad': [1, 2]}
  而 DiaryEntry.EMOTIONS 早已是 10 档量表，于是 6~10 档永远筛不出来，
  且 4/5 档（思考/愉快）被误判为 happy。

现在的契约（分组定义在 src/diary/diary.py，接口不再自己硬编码）：
  - 传英文分组键：happy / neutral / sad，按 EMOTION_FILTER_GROUPS 匹配
  - 传中文标签（如「疲惫」）或数字档位（如 "7"）：精确匹配
  - 无法识别的值：不做筛选，返回全部

运行：
  python -m pytest tests/test_diary_review_filter.py -v
"""

import os
import shutil
import sys
import types
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def client(monkeypatch):
    """使用临时日记文件的测试客户端。"""
    try:
        import flask_cors  # noqa: F401
    except ImportError:
        stub = types.ModuleType("flask_cors")
        stub.CORS = lambda app=None, **kw: (lambda f: f)
        sys.modules["flask_cors"] = stub

    from src.diary import diary as diary_module

    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    instance = diary_module.Diary(data_file=os.path.join(tmp, "diary.json"))

    # 写入 1..10 各一档
    for level in range(1, 11):
        instance.add_entry(emotion_level=level, biggest_event=f"level-{level}")

    monkeypatch.setattr(diary_module, "_diary_instance", instance)

    import app as mainapp

    mainapp.app.config["TESTING"] = True
    try:
        yield mainapp.app.test_client()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _events(response):
    return [e["biggest_event"] for e in response.get_json()["entries"]]


def test_filter_groups_are_defined_on_the_scale(client):
    """分组必须覆盖整个 10 档量表，没有遗漏的档位。"""
    from src.diary.diary import DiaryEntry

    covered = set()
    for levels in DiaryEntry.EMOTION_FILTER_GROUPS.values():
        covered |= set(levels)

    assert covered == set(range(
        DiaryEntry.EMOTION_MIN_LEVEL, DiaryEntry.EMOTION_MAX_LEVEL + 1
    )), f"分组未覆盖全部档位，缺少 {sorted(set(range(1, 11)) - covered)}"


def test_high_levels_are_reachable_by_group(client):
    """6~10 档必须能被筛到（旧实现最高只到 5）。"""
    data = client.get("/api/diary/review?emotion=happy").get_json()
    levels = {e["emotion_level"] for e in data["entries"]}
    assert levels & {6, 7, 8, 9}, f"happy 分组筛不到高档位，实际 {sorted(levels)}"


def test_filter_by_exact_label(client):
    """按中文标签精确筛选，例如「疲惫」（第 10 档）。"""
    resp = client.get("/api/diary/review?emotion=疲惫")
    assert _events(resp) == ["level-10"]


def test_filter_by_exact_level(client):
    """按数字档位精确筛选。"""
    resp = client.get("/api/diary/review?emotion=7")
    assert _events(resp) == ["level-7"]


def test_unknown_filter_returns_all(client):
    """无法识别的筛选值不应把结果筛空。"""
    resp = client.get("/api/diary/review?emotion=not-a-real-filter")
    assert len(resp.get_json()["entries"]) == 10
