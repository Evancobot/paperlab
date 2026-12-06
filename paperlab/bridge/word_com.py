"""Word COM 桥：隐藏 Word 实例把 docx 转为 PDF。

仅在 Windows 且装了 Word 时可用；缺 pywin32 或 Word 时上层应捕获
WordNotAvailableError 降级（保留 docx，不中断出稿）。
实测基线：Word 2016+（ProgID = Word.Application），COM 版本 16.0。
"""

from __future__ import annotations

import atexit
import threading
from pathlib import Path

# Word 固定格式导出常量（避免依赖 win32com.client.constants 的类型库生成）
_WD_EXPORT_FORMAT_PDF = 17
_WD_DO_NOT_SAVE_CHANGES = 0
_PROG_IDS = ("Word.Application",)
_IDLE_EXIT_SECONDS = 300  # 空闲 5 分钟自动退出


class WordNotAvailableError(RuntimeError):
    pass


class WordBridge:
    """隐藏 Word 实例的进程内单例包装。"""

    _instance: "WordBridge | None" = None
    _lock = threading.Lock()

    def __init__(self):
        self._app = None
        self._idle_timer: threading.Timer | None = None
        atexit.register(self.shutdown)

    @classmethod
    def instance(cls) -> "WordBridge":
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
        """懒连接，返回 COM Application 对象；失败抛 WordNotAvailableError。"""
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
                raise WordNotAvailableError(f"无法启动 Word COM: {last_err}")
            try:
                self._app.Visible = 0  # 隐藏实例
                self._app.DisplayAlerts = 0  # 静默，不弹模态框
            except Exception:
                pass
            return self._app
        except ImportError as exc:
            raise WordNotAvailableError("pywin32 未安装") from exc

    # ---- docx -> PDF ----------------------------------------------
    def docx_to_pdf(self, docx_path: str | Path,
                    pdf_path: str | Path | None = None) -> Path:
        """用 Word 打开 docx 并导出 PDF，返回 PDF 路径。

        导出用固定格式接口 ExportAsFixedFormat，比 SaveAs 更稳，不依赖默认打印机。
        """
        docx_path = Path(docx_path).resolve()
        if not docx_path.exists():
            raise FileNotFoundError(f"找不到 docx：{docx_path}")
        if pdf_path is None:
            pdf_path = docx_path.with_suffix(".pdf")
        pdf_path = Path(pdf_path).resolve()
        pdf_path.parent.mkdir(parents=True, exist_ok=True)

        app = self.connect()
        doc = None
        try:
            doc = app.Documents.Open(str(docx_path), ReadOnly=True)
            doc.ExportAsFixedFormat(
                OutputFileName=str(pdf_path),
                ExportFormat=_WD_EXPORT_FORMAT_PDF,
                OpenAfterExport=False,
                OptimizeFor=0,           # wdExportOptimizeForPrint
                Range=0,                # wdExportAllDocument
                Item=0,                 # wdExportDocumentContent
                IncludeDocProps=True,
                KeepIRM=True,
                CreateBookmarks=1,      # wdExportCreateHeadingBookmarks
                DocStructureTags=True,
                BitmapMissingFonts=True,
                UseISO19005_1=False,
            )
        finally:
            if doc is not None:
                try:
                    doc.Close(_WD_DO_NOT_SAVE_CHANGES)
                except Exception:
                    pass
        self._schedule_idle_exit()
        if not pdf_path.exists():
            raise WordNotAvailableError(f"Word 未产出 PDF：{pdf_path}")
        return pdf_path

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
                self._app.Quit(_WD_DO_NOT_SAVE_CHANGES)
            except Exception:
                pass
            self._app = None


def cleanup_orphans() -> int:
    """启动时清理残留 Word 进程，返回结束的进程数。"""
    import subprocess

    result = subprocess.run(
        ["taskkill", "/F", "/IM", "WINWORD.EXE", "/T"],
        capture_output=True, text=True,
    )
    return result.stdout.count("成功") + result.stdout.count("SUCCESS")
