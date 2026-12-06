"""Origin COM 桥：隐藏实例单例、写表、绘图、导出、超时与残留清理。

仅在本机装了 Origin 时可用；缺失时上层降级到 matplotlib，绝不报错中断。
实测基线：Origin 2026b，ProgID = Origin.Application。
"""

from __future__ import annotations

import atexit
import threading
from pathlib import Path

from ..core.dataset import Dataset

_IDLE_EXIT_SECONDS = 300  # 空闲 5 分钟自动 Exit
_PROG_IDS = ("Origin.Application", "Origin.ApplicationSI")


class OriginNotAvailableError(RuntimeError):
    pass


class OriginBridge:
    """隐藏 Origin 实例的进程内单例包装。"""

    _instance: "OriginBridge | None" = None
    _lock = threading.Lock()

    def __init__(self):
        self._app = None
        self._idle_timer: threading.Timer | None = None
        atexit.register(self.shutdown)

    @classmethod
    def instance(cls) -> "OriginBridge":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @classmethod
    def is_available(cls) -> bool:
        try:
            import win32com.client  # noqa: F401
            import pythoncom  # noqa: F401
            return True
        except ImportError:
            return False

    def connect(self):
        """懒连接，返回 COM Application 对象；失败抛 OriginNotAvailableError。"""
        if self._app is not None:
            self._cancel_idle()
            return self._app
        try:
            import pythoncom
            import win32com.client

            pythoncom.CoInitialize()
            last_err = None
            for prog_id in _PROG_IDS:
                try:
                    self._app = win32com.client.Dispatch(prog_id)
                    break
                except Exception as exc:  # COM 异常类型因机器而异
                    last_err = exc
            if self._app is None:
                raise OriginNotAvailableError(f"无法启动 Origin COM: {last_err}")
            self._app.Visible = 0  # 隐藏实例
            return self._app
        except ImportError as exc:
            raise OriginNotAvailableError("pywin32 未安装") from exc

    # ---- 数据与绘图 -----------------------------------------------
    def push_dataset(self, dataset: Dataset) -> str:
        """把 Dataset 写进新工作簿，返回工作表名称。"""
        app = self.connect()
        app.Execute('newbook name:="PaperLab" sheet:=1 option:=lsname;')
        wb = app.WorksheetPages(app.WorksheetPages.Count - 1)
        ws = wb.Layers(0)
        frame = dataset.analysis_frame()
        for col_idx, col in enumerate(frame.columns):
            ws.Cols(col_idx).LongName = dataset.meta(col).long_name or col
            ws.Cols(col_idx).Units = dataset.meta(col).units
            ws.Cols(col_idx).Comments = dataset.meta(col).comment
            values = frame[col].to_numpy()
            ws.SetData(values, 0, col_idx)
        return ws.Name

    def plot_and_export(self, dataset: Dataset, template: str, x: str, y: str,
                        out_path: str | Path, dpi: int = 300) -> Path:
        """套 Origin 模板出图并导出 PNG（高保真通道）。"""
        app = self.connect()
        ws_name = self.push_dataset(dataset)
        out_path = Path(out_path)
        # LabTalk：plotxy 套模板，expGraph 导出
        labtalk = (
            f'plotxy iy:=[{ws_name}]1!({x},{y}) plot:=200 template:="{template}";'
            f'expGraph type:=png path:="{out_path.parent}" filename:="{out_path.stem}" '
            f'tr.unit:=2 tr.width:=4000 DPI:={dpi};'
        )
        app.Execute(labtalk)
        self._schedule_idle_exit()
        if not out_path.exists():
            raise OriginNotAvailableError(f"Origin 未产出文件: {out_path}")
        return out_path

    # ---- 生命周期 -------------------------------------------------
    def _schedule_idle_exit(self) -> None:
        self._cancel_idle()
        self._idle_timer = threading.Timer(_IDLE_EXIT_SECONDS, self.shutdown)
        self._idle_timer.daemon = True
        self._idle_timer.start()

    def _cancel_idle(self) -> None:
        if self._idle_timer is not None:
            self._idle_timer.cancel()
            self._idle_timer = None

    def shutdown(self) -> None:
        self._cancel_idle()
        if self._app is not None:
            try:
                self._app.Exit()
            except Exception:
                pass
            self._app = None


def cleanup_orphans() -> int:
    """启动时清理残留 Origin 进程，返回结束的进程数。"""
    import subprocess

    result = subprocess.run(
        ["taskkill", "/F", "/IM", "Origin64.exe", "/T"],
        capture_output=True, text=True,
    )
    return result.stdout.count("成功") + result.stdout.count("SUCCESS")
