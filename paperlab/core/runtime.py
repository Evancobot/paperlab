"""运行时环境：冻结态/源码态资源路径与应用日志。

- 资源（如图标）在 PyInstaller 冻结后位于解包目录 sys._MEIPASS，
  源码运行时位于包内 resources 目录。
- 用户可写数据（日志）统一放 %LOCALAPPDATA%\\PaperLab，
  不能写 Program Files 安装目录。
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path

APP_DIR_NAME = "PaperLab"
LOG_SUBDIR = "logs"
LOG_FILE_NAME = "paperlab.log"
_LOG_RETENTION_DAYS = 14


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包后的环境里。"""
    return bool(getattr(sys, "frozen", False))


def resource_root() -> Path:
    """只读资源根目录（冻结后为 _MEIPASS，源码态为 paperlab 包目录）。"""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    """按相对片段拼出资源文件的绝对路径。"""
    return resource_root().joinpath(*parts)


def app_data_dir() -> Path:
    """当前用户可写的应用数据目录，按需创建。"""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    target = Path(base) / APP_DIR_NAME
    target.mkdir(parents=True, exist_ok=True)
    return target


def log_dir() -> Path:
    target = app_data_dir() / LOG_SUBDIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def log_file_path() -> Path:
    return log_dir() / LOG_FILE_NAME


def setup_logging(level: int = logging.INFO) -> Path:
    """配置根日志：控制台 + 按天滚动文件，返回日志文件路径。

    冻结的 GUI 程序没有控制台，文件处理器是现场排查的唯一依据；
    重复调用安全（避免测试或二次初始化产生重复 handler）。
    """
    log_path = log_file_path()
    root = logging.getLogger()
    root.setLevel(level)

    if any(getattr(h, "_paperlab_log", False) for h in root.handlers):
        return log_path

    fmt = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S")

    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_path, when="midnight", backupCount=_LOG_RETENTION_DAYS,
        encoding="utf-8")
    file_handler.setFormatter(fmt)
    file_handler._paperlab_log = True  # type: ignore[attr-defined]
    root.addHandler(file_handler)

    if not is_frozen():
        stream = logging.StreamHandler()
        stream.setFormatter(fmt)
        stream._paperlab_log = True  # type: ignore[attr-defined]
        root.addHandler(stream)

    # 第三方库降噪
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)
    return log_path
