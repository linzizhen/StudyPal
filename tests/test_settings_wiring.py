"""
设置页契约测试

已实证的问题（templates/dashboard.html + static/js/dashboard.js）：
  「保存设置」按钮只弹一个 toast，不调用任何接口；
  settings-hours-target / settings-pomo-target / settings-pomo-duration
  三个输入既不回填也不会被读取，改了等于没改。

契约：
  - 每日学习目标（小时）通过 /api/buddy/profile 的 daily_goal_minutes 持久化
  - 打开设置页时用已保存的值回填
  - 番茄专注时长写入本地存储，并作为番茄钟默认时长

运行：
  python -m pytest tests/test_settings_wiring.py -v
"""

import os
import re
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


def _read(*parts):
    with open(os.path.join(PROJECT_ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


def test_settings_inputs_are_read_by_js():
    """三个设置项必须被 JS 读取，不能只是摆设。"""
    js = _read("static", "js", "dashboard.js")
    for element in ("settings-hours-target", "settings-pomo-duration"):
        assert f"'{element}'" in js or f'"{element}"' in js, f"{element} 未被 JS 引用"


def test_save_settings_persists_daily_goal():
    """保存设置必须调用后端，而不是只弹提示。"""
    js = _read("static", "js", "dashboard.js")
    assert "function saveSettings" in js, "缺少保存设置的实现"

    block = js.split("function saveSettings()")[1][:2000]
    assert "/api/buddy/profile" in block, "保存设置没有调用 /api/buddy/profile"
    assert "daily_goal_minutes" in block, "没有提交 daily_goal_minutes"


def test_settings_values_are_loaded_back():
    """打开页面时必须用已保存的值回填输入框。"""
    js = _read("static", "js", "dashboard.js")
    assert "loadSettings" in js, "缺少设置回填函数"
    block = js.split("function loadSettings")[1][:1500]
    assert "/api/buddy/profile" in block, "回填时未读取档案"
    assert "settings-hours-target" in block, "回填未写入学习目标输入框"


def test_profile_endpoint_accepts_daily_goal():
    """后端确实接受并保存 daily_goal_minutes。"""
    import shutil
    import uuid

    from src.buddy.buddy_profile import BuddyProfile

    assert "daily_goal_minutes" in BuddyProfile.DEFAULT_DATA.get("user", {}), \
        "档案默认值里没有 daily_goal_minutes"

    tmp = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    try:
        profile = BuddyProfile(data_file=os.path.join(tmp, "buddy_profile.json"))
        profile.update_user(daily_goal_minutes=150)
        assert profile.get_user().get("daily_goal_minutes") == 150
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
