"""非阻塞计算：统计过程下沉到 QThread，避免大数据量冻结界面。

架构约定（临摹计划第 4 节）：超过交互阈值（150ms）的计算不得占用 UI 线程。
StatsWorker 把 run_procedure 丢给工作线程，结果/错误以 Qt 信号回送主线程；
Dataset 在计算期间只读不写，过程本身无状态，线程安全由"分析期间不编辑数据"保证。
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal

from ..stats.registry import run_procedure


class _TaskRunner(QObject):
    """真正驻留工作线程的对象。"""

    succeeded = Signal(str, object, dict)   # key, PivotTable, arguments
    failed = Signal(str, str)               # key, 错误信息

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self, key: str, dataset, arguments: dict) -> None:
        try:
            table = run_procedure(key, dataset, arguments)
        except Exception as exc:  # 过程里的任何异常都回送，不让线程静默死掉
            self.failed.emit(key, f"{type(exc).__name__}: {exc}")
            return
        self.succeeded.emit(key, table, arguments)


class StatsWorker(QObject):
    """主线程侧句柄：start() 发起一次计算，信号通知完成。

    用法：
        worker = StatsWorker(self)
        worker.succeeded.connect(show_table)
        worker.failed.connect(show_error)
        worker.start("one_way_anova", dataset, args)

    运行期间 worker 会自动登记到 _ALIVE，避免局部变量被回收导致
    QThread 析构崩溃；finished 后由 _cleanup 移除登记。
    """

    succeeded = Signal(str, object, dict)
    failed = Signal(str, str)
    started = Signal(str)
    finished = Signal(str)

    # 存活中的 worker 集合：线程未结束前禁止 GC
    _ALIVE: set["StatsWorker"] = set()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread: QThread | None = None
        self._runner: _TaskRunner | None = None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def start(self, key: str, dataset, arguments: dict) -> None:
        if self.busy:
            raise RuntimeError("上一个统计任务尚未完成")
        self._thread = QThread(self)
        self._runner = _TaskRunner()
        self._runner.moveToThread(self._thread)

        # 线程启动后立刻执行任务；runner 的信号是排队连接，槽在主线程跑
        self._thread.started.connect(
            lambda: self._runner.run(key, dataset, arguments))
        self._runner.succeeded.connect(self._on_succeeded)
        self._runner.failed.connect(self._on_failed)
        # 任务结束即退出线程并清理
        self._runner.succeeded.connect(self._thread.quit)
        self._runner.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._cleanup)

        StatsWorker._ALIVE.add(self)
        self.started.emit(key)
        self._thread.start()

    def _on_succeeded(self, key: str, table, arguments: dict) -> None:
        self.succeeded.emit(key, table, arguments)
        self.finished.emit(key)

    def _on_failed(self, key: str, message: str) -> None:
        self.failed.emit(key, message)
        self.finished.emit(key)

    def _cleanup(self) -> None:
        # 确保线程事件循环已完全退出，再回收对象，避免连续任务下的析构崩溃
        if self._thread is not None:
            self._thread.wait()
        if self._runner is not None:
            self._runner.deleteLater()
        if self._thread is not None:
            self._thread.deleteLater()
        self._runner = None
        self._thread = None
        StatsWorker._ALIVE.discard(self)
