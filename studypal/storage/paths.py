"""存储相关的数据文件定位。"""

from pathlib import Path

from config import DATA_DIR


def data_path(name: str) -> Path:
    """返回 data/ 下某个数据文件的路径（目录不存在时自动创建）。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Path(DATA_DIR) / name
