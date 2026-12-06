"""自动保存与崩溃恢复：定时把工程写入工程旁的 .pflab.autosave。"""

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .project import Project

AUTOSAVE_SUFFIX = ".autosave"
DEFAULT_INTERVAL_MS = 30_000


class AutoSaver(QObject):
    """周期触发保存；实际工程由宿主通过 save_project 回调提供。"""

    saved = Signal(str)
    failed = Signal(str)

    def __init__(self, project_provider, interval_ms: int = DEFAULT_INTERVAL_MS, parent=None):
        super().__init__(parent)
        self._provider = project_provider  # () -> Project
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.flush)
        self._dirty = False

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def mark_dirty(self) -> None:
        self._dirty = True

    def flush(self) -> None:
        if not self._dirty:
            return
        project = self._provider()
        if project is None:
            return
        try:
            target = self._autosave_path(project)
            target.parent.mkdir(parents=True, exist_ok=True)
            project.save(target)
            self._dirty = False
            self.saved.emit(str(target))
        except Exception as exc:  # 自动保存绝不能打断主流程
            self.failed.emit(str(exc))

    @staticmethod
    def _autosave_path(project: Project) -> Path:
        if project.path is not None:
            return project.path.with_name(project.path.name + AUTOSAVE_SUFFIX)
        return Path(tempfile.gettempdir()) / "paperlab" / ("untitled" + AUTOSAVE_SUFFIX)

    @staticmethod
    def find_recovery(original: Path) -> Path | None:
        """找原工程对应的自动保存文件，且比原工程新时才返回。"""
        candidate = original.with_name(original.name + AUTOSAVE_SUFFIX)
        if candidate.exists() and (not original.exists()
                                   or candidate.stat().st_mtime > original.stat().st_mtime):
            return candidate
        return None
