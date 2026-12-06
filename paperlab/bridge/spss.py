"""SPSS 桥：本期只做 .sav 读写（pyreadstat）；.sps 语法执行留 P2。

计划实测：SPSS 27 的 stats.exe -b 无头批处理在本机不生效，
语法执行降级为"GUI 守护 + OMS 落盘 + 文件监视 + 超时清理"，后续实现。
"""

from __future__ import annotations

from pathlib import Path

from ..core.dataset import Dataset
from ..io.sav import read_sav, write_sav


def is_sav_available() -> bool:
    try:
        import pyreadstat  # noqa: F401
        return True
    except ImportError:
        return False


def load_sav(path: str | Path) -> Dataset:
    return read_sav(path)


def save_sav(dataset: Dataset, path: str | Path) -> Path:
    return write_sav(dataset, path)


def generate_syntax(commands: list[str]) -> str:
    """把命令行拼成 .sps 文本（P2 执行通道用）。"""
    return "\n".join(line.strip() + "." for line in commands) + "\n"
