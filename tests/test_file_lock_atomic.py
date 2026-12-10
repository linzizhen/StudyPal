"""
JSON 原子读写回归测试

已实证的问题（src/utils/file_lock.py 的 atomic_write_json）：
  - 目标文件先 os.remove 再 os.rename，两步之间崩溃/断电会丢数据，
    且这段时间内读者看到的是"文件不存在"
  - 文件锁加在临时文件上，不同进程各写各的临时文件，锁形同虚设，
    并发写会互相覆盖

本测试锁定修复后的契约：写入是"同目录临时文件 + os.replace"的原子替换，
并发写之后目标文件必须仍是合法 JSON，且内容是某一次完整写入。
另外 .tmp 后缀的临时文件不能被遗忘在目录里。

运行：
  python -m pytest tests/test_file_lock_atomic.py -v
"""

import json
import os
import shutil
import sys
import threading
import uuid

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.utils import file_lock  # noqa: E402


@pytest.fixture
def workdir():
    """项目内临时目录（沙箱禁止写系统临时目录）。"""
    path = os.path.join(PROJECT_ROOT, ".pytest-tmp", uuid.uuid4().hex[:8])
    os.makedirs(path, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def test_write_replaces_target_without_missing_window(workdir, monkeypatch):
    """替换目标文件时不得出现"先删除再改名"的空窗期。

    做法：监视 os.remove，若写入流程对目标文件调用它即判定失败。
    """
    target = os.path.join(workdir, "data.json")
    file_lock.atomic_write_json(target, {"v": 1})

    removed = []
    real_remove = os.remove

    def spy_remove(path, *args, **kwargs):
        removed.append(str(path))
        return real_remove(path, *args, **kwargs)

    monkeypatch.setattr(os, "remove", spy_remove)

    file_lock.atomic_write_json(target, {"v": 2})

    assert target not in removed, "写入流程删除了目标文件，存在丢数据窗口"
    assert json.load(open(target, encoding="utf-8")) == {"v": 2}


def test_no_temp_files_left_behind(workdir):
    """写入完成后目录里不应残留临时文件。"""
    target = os.path.join(workdir, "data.json")
    file_lock.atomic_write_json(target, {"v": 1})

    leftovers = [n for n in os.listdir(workdir) if n != "data.json"]
    assert not leftovers, f"残留临时文件：{leftovers}"


def test_concurrent_writes_keep_file_valid(workdir):
    """多线程并发写后，文件必须仍是合法 JSON 且等于某一次完整写入。"""
    target = os.path.join(workdir, "concurrent.json")

    def writer(index):
        for _ in range(20):
            file_lock.atomic_write_json(target, {"writer": index, "payload": "x" * 200})

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with open(target, encoding="utf-8") as handle:
        data = json.load(handle)
    assert data["payload"] == "x" * 200
    assert 0 <= data["writer"] < 8


def test_read_returns_default_for_corrupt_file(workdir):
    """损坏的 JSON 不应抛异常，而是返回默认值。"""
    target = os.path.join(workdir, "broken.json")
    with open(target, "w", encoding="utf-8") as handle:
        handle.write("{ not json")

    assert file_lock.atomic_read_json(target, {"fallback": True}) == {"fallback": True}
