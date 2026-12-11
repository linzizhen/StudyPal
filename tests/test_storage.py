"""存储层测试：原子写入、容错读取、并发。"""

import json
import os
import threading

import pytest

from studypal.storage import JsonStore, atomic_read_json, atomic_write_json


def test_write_then_read_roundtrip(tmp_path):
    path = tmp_path / "a.json"
    atomic_write_json(path, {"你好": [1, 2, 3]})
    assert atomic_read_json(path) == {"你好": [1, 2, 3]}


def test_missing_file_returns_default(tmp_path):
    assert atomic_read_json(tmp_path / "nope.json", {"fallback": True}) == {"fallback": True}


def test_corrupt_file_returns_default(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ not json", encoding="utf-8")
    assert atomic_read_json(path, {"ok": False}) == {"ok": False}


def test_write_never_removes_target_first(tmp_path, monkeypatch):
    """写入不得先删除目标文件（那会留下丢数据的窗口）。"""
    path = tmp_path / "b.json"
    atomic_write_json(path, {"v": 1})

    removed = []
    real_remove = os.remove

    def spy(target, *args, **kwargs):
        removed.append(str(target))
        return real_remove(target, *args, **kwargs)

    monkeypatch.setattr(os, "remove", spy)
    atomic_write_json(path, {"v": 2})

    assert str(path) not in removed
    assert json.loads(path.read_text(encoding="utf-8")) == {"v": 2}


def test_no_temp_files_left(tmp_path):
    path = tmp_path / "c.json"
    atomic_write_json(path, {"v": 1})
    assert [p.name for p in tmp_path.iterdir()] == ["c.json"]


def test_concurrent_writes_keep_file_valid(tmp_path):
    """并发写之后文件仍必须是某一次完整写入的结果。"""
    path = tmp_path / "d.json"

    def writer(index):
        for _ in range(15):
            atomic_write_json(path, {"writer": index, "payload": "x" * 100})

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["payload"] == "x" * 100
    assert 0 <= data["writer"] < 6


def test_json_store_update_persists(tmp_path):
    store = JsonStore(tmp_path / "e.json", {"count": 0})

    def increment(data):
        data["count"] += 1
        return data

    store.update(increment)
    store.update(increment)
    assert store.load()["count"] == 2
