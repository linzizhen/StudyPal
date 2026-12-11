"""
JSON 文件存储

两个核心保证：
  1. 写入是原子的：先写同目录临时文件并 fsync，再 os.replace 一步替换。
     读者要么看到旧内容，要么看到新内容，不会看到半截文件。
  2. 读取是容错的：文件不存在或内容损坏时返回默认值，不让应用起不来。
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Optional

# 进程内互斥：同一进程的多线程读改写不互相覆盖。
# 多进程场景请依赖原子替换（os.replace）与外部锁。
_WRITE_LOCK = threading.RLock()


def ensure_dir(path: Path) -> None:
    """确保目标文件所在目录存在。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def atomic_read_json(path: Path, default: Optional[Any] = None) -> Any:
    """读取 JSON；文件不存在或损坏时返回默认值。"""
    path = Path(path)
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return default


def atomic_write_json(path: Path, data: Any) -> None:
    """原子写入 JSON。

    实现要点（顺序很重要）：
      1. 写到同目录的临时文件（同一文件系统才能保证 replace 原子）
      2. flush + fsync，确保数据真正落盘
      3. os.replace 原子替换目标文件
      4. 失败时清理临时文件并原样抛出异常
    """
    path = Path(path)
    ensure_dir(path)

    with _WRITE_LOCK:
        tmp_path = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with tmp_path.open("w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, path)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise


class JsonStore:
    """一个 JSON 文件的最小封装，供各领域模块复用。"""

    def __init__(self, path: Path, default: Any):
        self.path = Path(path)
        self.default = default

    def load(self) -> Any:
        data = atomic_read_json(self.path, self.default)
        return self.default if data is None else data

    def save(self, data: Any) -> None:
        atomic_write_json(self.path, data)

    def update(self, mutator) -> Any:
        """读-改-写：mutator 接收当前数据并返回新数据。"""
        with _WRITE_LOCK:
            data = self.load()
            new_data = mutator(data)
            self.save(new_data)
            return new_data
