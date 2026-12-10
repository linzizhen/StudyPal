"""
路由唯一性回归测试

已实证的问题：
  - /api/home 同时注册在 routes/home.py 与 routes/user.py
  - /api/buddy/roles 同时注册在 routes/home.py（旧角色表）与 routes/buddy.py

同一路径注册两次时，Flask 按注册顺序命中第一个，行为取决于导入顺序；
旧表还会返回与 BUDDY_ROLES 不一致的角色（如「学姐」「督学」）。

运行：
  python -m pytest tests/test_route_uniqueness.py -v
"""

import os
import re
import sys
from collections import Counter

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture(scope="module")
def flask_app():
    import types

    try:
        import flask_cors  # noqa: F401
    except ImportError:
        stub = types.ModuleType("flask_cors")
        stub.CORS = lambda app=None, **kw: (lambda f: f)
        sys.modules["flask_cors"] = stub
    import app as mainapp

    return mainapp.app


def test_no_duplicate_rule_and_method(flask_app):
    """同一路径与同一方法不得注册两次。"""
    seen = Counter()
    for rule in flask_app.url_map.iter_rules():
        methods = frozenset(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
        seen[(str(rule), methods)] += 1

    duplicates = [key for key, count in seen.items() if count > 1]
    assert not duplicates, f"重复注册的路由：{duplicates}"


def test_buddy_roles_match_buddy_roles_module(flask_app):
    """/api/buddy/roles 返回的角色必须来自 BUDDY_ROLES 唯一真源。"""
    from src.buddy.buddy_roles import BUDDY_ROLES

    client = flask_app.test_client()
    data = client.get("/api/buddy/roles").get_json()

    ids = {role["id"] for role in data.get("roles", [])}
    assert ids == set(BUDDY_ROLES), (
        f"端点返回的角色 {sorted(ids)} 与 BUDDY_ROLES {sorted(BUDDY_ROLES)} 不一致"
    )


def test_buddy_role_list_in_dashboard_matches_backend():
    """前端角色列表的 data-buddy 值必须都能在后端找到（xuejie 是 senior 的别名）。"""
    from src.buddy.buddy_roles import BUDDY_ROLES

    with open(os.path.join(PROJECT_ROOT, "templates", "dashboard.html"), encoding="utf-8") as handle:
        html = handle.read()

    buddy_ids = set(re.findall(r'data-buddy="([^"]+)"', html))
    aliases = {"xuejie"}
    unknown = buddy_ids - set(BUDDY_ROLES) - aliases
    assert not unknown, f"前端列表里有后端不存在的角色：{sorted(unknown)}"
