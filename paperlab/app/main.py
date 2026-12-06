"""主窗口：菜单、快捷键、最近文件、工作表容器、自动保存、崩溃恢复。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QAction, QKeySequence, QUndoStack
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QMainWindow, QMessageBox, QTabWidget, QLabel,
    QInputDialog, QWidget, QVBoxLayout,
)

from ..core.autosave import AutoSaver
from ..core.dataset import Dataset
from ..core.project import Project, PF_EXT
from ..core.worker import StatsWorker
from ..io.readers import read_table
from ..io.sav import read_sav, write_sav
from ..io.writers import export_dataset
from ..plot.export import export_graph
from ..plot.model import Page, LayerSpec, PlotSpec, AxisSpec, P0_CHARTS
from ..plot.render_mpl import render_page
from ..stats.registry import all_procedures
from ..stats.narrative import build_narrative
from ..stats.procedures import (  # noqa: F401 导入即注册 9 个 P0 过程
    descriptives, frequencies, crosstab, ttest, anova, correlation, regression,
)
from ..ui.worksheet import WorksheetView
from ..ui.pivotview import PivotView
from ..ui.dialogs.column_dialog import ColumnMetaDialog
from ..ui.dialogs.proc_dialog import ProcedureDialog

ORG = "PaperLab"
APP_NAME = "PaperLab"
RECENT_KEY = "recent_files"
MAX_RECENT = 8

TABLE_FILTER = "数据文件 (*.csv *.txt *.tsv *.dat *.xlsx *.xls *.dta *.parquet);;所有文件 (*.*)"
SAV_FILTER = "SPSS 数据 (*.sav)"
PROJECT_FILTER = f"PaperLab 工程 (*{PF_EXT})"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PaperLab 论文工作台")
        self.resize(1280, 820)
        self.settings = QSettings(ORG, APP_NAME)

        self.project = Project()
        self.tabs = QTabWidget(self)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.setCentralWidget(self.tabs)

        self.undo_stack = QUndoStack(self)
        self._autosaver = AutoSaver(lambda: self.project, parent=self)
        self._autosaver.saved.connect(lambda p: self.statusBar().showMessage(f"已自动保存 {p}", 3000))
        self._autosaver.start()

        self._build_menus()
        self._build_statusbar()
        self._refresh_recent_menu()
        self._new_blank_dataset()

    # ---- 菜单 -----------------------------------------------------
    def _build_menus(self) -> None:
        bar = self.menuBar()

        m_file = bar.addMenu("文件(&F)")
        self._act(m_file, "新建工程", QKeySequence.New, self._new_project)
        self._act(m_file, "打开工程…", QKeySequence.Open, self._open_project)
        self._act(m_file, "保存工程", QKeySequence.Save, self._save_project)
        self._act(m_file, "工程另存为…", "Ctrl+Shift+S", self._save_project_as)
        m_file.addSeparator()
        self._act(m_file, "导入数据…", "Ctrl+I", self._import_data)
        self._act(m_file, "打开 SPSS .sav…", "", self._import_sav)
        self._act(m_file, "导出当前表…", "Ctrl+E", self._export_current)
        self._act(m_file, "另存为 SPSS .sav…", "", self._export_sav)
        m_file.addSeparator()
        self.recent_menu = m_file.addMenu("最近打开")
        m_file.addSeparator()
        self._act(m_file, "退出", QKeySequence.Quit, self.close)

        m_edit = bar.addMenu("编辑(&E)")
        self._act(m_edit, "撤销", QKeySequence.Undo, self.undo_stack.undo)
        self._act(m_edit, "重做", QKeySequence.Redo, self.undo_stack.redo)
        m_edit.addSeparator()
        self._act(m_edit, "列属性…", "", self._edit_column)
        self._act(m_edit, "新增列…", "", self._add_column)
        self._act(m_edit, "删除当前列", "", self._delete_column)

        m_plot = bar.addMenu("绘图(&G)")
        for chart in P0_CHARTS:
            self._act(m_plot, f"生成 {chart} 图…", "", lambda checked=False, c=chart: self._quick_plot(c))
        m_plot.addSeparator()
        self._act(m_plot, "导出当前图为 300dpi PNG…", "", self._export_plot_png)

        m_analyze = bar.addMenu("分析(&A)")
        for spec in all_procedures():
            self._act(m_analyze, spec.name + "…", "",
                      lambda checked=False, s=spec: self._run_procedure_dialog(s))

        m_help = bar.addMenu("帮助(&H)")
        self._act(m_help, "关于", "", self._about)

    def _act(self, menu, text: str, shortcut, slot) -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    def _build_statusbar(self) -> None:
        self.status_label = QLabel("就绪")
        self.statusBar().addWidget(self.status_label)

    # ---- 数据集与标签页 -------------------------------------------
    def _new_blank_dataset(self) -> None:
        import pandas as pd

        df = pd.DataFrame({"列1": [float("nan")] * 10})
        self.project = Project()
        self.project.add_dataset(Dataset.from_dataframe(df, "DataSet1"))
        self._rebuild_tabs()

    def _rebuild_tabs(self) -> None:
        self.tabs.clear()
        for ds in self.project.datasets:
            view = WorksheetView(ds, self)
            view.model_.dataChanged.connect(self._mark_dirty)
            self.tabs.addTab(view, ds.name)
        self._update_status()

    def _current_view(self) -> WorksheetView | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, WorksheetView) else None

    def _current_dataset(self) -> Dataset | None:
        view = self._current_view()
        return view.dataset if view else None

    def _close_tab(self, index: int) -> None:
        widget = self.tabs.widget(index)
        # 输出表/图等非工作表标签页可直接关闭，不动数据集
        if not isinstance(widget, WorksheetView):
            self.tabs.removeTab(index)
            return
        if len(self.project.datasets) <= 1:
            QMessageBox.information(self, "提示", "至少保留一张工作表。")
            return
        ds_index = self.project.datasets.index(widget.dataset)
        del self.project.datasets[ds_index]
        self.tabs.removeTab(index)
        self._mark_dirty()
        self._update_status()

    # ---- 文件操作 -------------------------------------------------
    def _new_project(self) -> None:
        self._new_blank_dataset()
        self.project.path = None
        self._mark_dirty()

    def _open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "打开工程", filter=PROJECT_FILTER)
        if path:
            self._load_project(Path(path))

    def _load_project(self, path: Path) -> None:
        try:
            self.project = Project.load(path)
        except Exception as exc:
            QMessageBox.critical(self, "打开失败", f"{path}\n{exc}")
            return
        self._rebuild_tabs()
        self._push_recent(str(path))
        self.status_label.setText(f"已打开 {path.name}")
        self._check_recovery(path)

    def _check_recovery(self, path: Path) -> None:
        recovery = AutoSaver.find_recovery(path)
        if recovery and QMessageBox.question(
            self, "崩溃恢复",
            f"发现比工程更新的自动保存文件：\n{recovery}\n\n是否恢复？",
        ) == QMessageBox.Yes:
            self.project = Project.load(recovery)
            self._rebuild_tabs()

    def _save_project(self) -> None:
        if self.project.path is None:
            self._save_project_as()
        else:
            self._do_save(self.project.path)

    def _save_project_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "工程另存为", "untitled.pflab", PROJECT_FILTER)
        if path:
            self._do_save(Path(path))

    def _do_save(self, path: Path) -> None:
        try:
            saved = self.project.save(path)
            self._push_recent(str(saved))
            self.status_label.setText(f"已保存 {saved}")
        except Exception as exc:
            QMessageBox.critical(self, "保存失败", str(exc))

    def _import_data(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "导入数据", filter=TABLE_FILTER)
        for p in paths:
            try:
                ds = read_table(p)
                self.project.add_dataset(ds)
                self._rebuild_tabs()
                self._mark_dirty()
            except Exception as exc:
                QMessageBox.critical(self, "导入失败", f"{p}\n{exc}")

    def _import_sav(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "打开 .sav", filter=SAV_FILTER)
        if not path:
            return
        try:
            self.project.add_dataset(read_sav(path))
            self._rebuild_tabs()
            self._mark_dirty()
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", str(exc))

    def _export_current(self) -> None:
        ds = self._current_dataset()
        if ds is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出", f"{ds.name}.xlsx",
            "Excel (*.xlsx);;CSV (*.csv);;Parquet (*.parquet)")
        if path:
            export_dataset(ds, path)
            self.status_label.setText(f"已导出 {path}")

    def _export_sav(self) -> None:
        ds = self._current_dataset()
        if ds is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "另存为 .sav", f"{ds.name}.sav", SAV_FILTER)
        if path:
            try:
                write_sav(ds, path)
                self.status_label.setText(f"已写出 {path}")
            except Exception as exc:
                QMessageBox.critical(self, "写出失败", str(exc))

    # ---- 编辑 -----------------------------------------------------
    def _edit_column(self) -> None:
        view = self._current_view()
        if view is None:
            return
        current = view.currentIndex()
        col = current.column() if current.isValid() else 0
        meta = view.dataset.metas[col]
        dlg = ColumnMetaDialog(meta, self)
        if dlg.exec() and dlg.renamed_to():
            view.dataset.rename_column(meta.name, dlg.renamed_to())
        view.refresh()
        self._mark_dirty()

    def _add_column(self) -> None:
        ds = self._current_dataset()
        if ds is None:
            return
        name, ok = QInputDialog.getText(self, "新增列", "列名：")
        if ok and name.strip():
            ds.add_column(name.strip())
            self._current_view().refresh()
            self._mark_dirty()

    def _delete_column(self) -> None:
        view = self._current_view()
        if view is None:
            return
        col = view.currentIndex().column()
        view.dataset.remove_column(col)
        view.refresh()
        self._mark_dirty()

    # ---- 绘图 -----------------------------------------------------
    def _quick_plot(self, chart: str) -> None:
        ds = self._current_dataset()
        if ds is None or ds.n_cols < 2:
            QMessageBox.information(self, "提示", "至少需要两列数据。")
            return
        cols = ds.columns
        x, ok = QInputDialog.getItem(self, "选择 X 列", "X：", cols, 0, False)
        if not ok:
            return
        y, ok = QInputDialog.getItem(self, "选择 Y 列", "Y：", cols, min(1, len(cols) - 1), False)
        if not ok:
            return
        x_meta, y_meta = ds.meta(x), ds.meta(y)
        page = Page(
            name=f"Graph_{chart}",
            dataset_name=ds.name,
            layers=[LayerSpec(
                title="",
                x_axis=AxisSpec(label=x_meta.long_name or x, unit=x_meta.units),
                y_axis=AxisSpec(label=y_meta.long_name or y, unit=y_meta.units),
                plots=[PlotSpec(chart=chart, x=x, y=y, label=y_meta.long_name or y)],
            )],
        )
        try:
            fig = render_page(ds, page)
        except Exception as exc:
            QMessageBox.critical(self, "绘图失败", str(exc))
            return
        self.project.graphs.append(_page_to_dict(page))
        self._show_figure(fig, page.name)
        self._mark_dirty()

    def _show_figure(self, fig, name: str) -> None:
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

        canvas = FigureCanvasQTAgg(fig)
        canvas.setWindowTitle(name)
        canvas.resize(900, 600)
        self._figure_windows = getattr(self, "_figure_windows", [])
        self._figure_windows.append(canvas)
        canvas.show()

    def _export_plot_png(self) -> None:
        ds = self._current_dataset()
        if ds is None or not self.project.graphs:
            QMessageBox.information(self, "提示", "请先生成一张图。")
            return
        raw = self.project.graphs[-1]
        path, _ = QFileDialog.getSaveFileName(self, "导出 PNG", f"{raw['name']}.png",
                                              "PNG (*.png);;PDF (*.pdf);;TIFF (*.tif);;SVG (*.svg)")
        if path:
            page = Page.from_json(_json_dumps(raw))
            export_graph(ds, page, path, dpi=300)
            self.status_label.setText(f"图已导出（300 dpi）：{path}")

    # ---- 统计分析 -------------------------------------------------
    def _run_procedure_dialog(self, spec) -> None:
        ds = self._current_dataset()
        if ds is None:
            QMessageBox.information(self, "提示", "请先打开一张数据表。")
            return
        dlg = ProcedureDialog(spec, ds, self)
        if not dlg.exec():
            return
        try:
            arguments = dlg.collect_arguments()
        except ValueError as exc:
            QMessageBox.warning(self, "参数不完整", str(exc))
            return

        worker = StatsWorker(self)
        worker.started.connect(lambda k: self.status_label.setText(f"正在计算：{spec.name}…"))
        worker.failed.connect(
            lambda k, msg: QMessageBox.critical(self, "分析失败", msg))
        worker.succeeded.connect(
            lambda k, table, args, s=spec: self._show_procedure_output(s, table, args))
        worker.finished.connect(lambda k: self._update_status())
        worker.start(spec.key, ds, arguments)
        # 挂到窗口属性上，防止局部变量被回收导致线程中断
        self._stats_workers = getattr(self, "_stats_workers", [])
        self._stats_workers.append(worker)
        worker.finished.connect(lambda k, w=worker: self._reap_worker(w))

    def _reap_worker(self, worker: StatsWorker) -> None:
        workers = getattr(self, "_stats_workers", [])
        if worker in workers:
            workers.remove(worker)

    def _show_procedure_output(self, spec, table, arguments: dict) -> None:
        """输出标签页：PivotView 输出表 + 方法/结果文字解读。"""
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(8, 8, 8, 8)

        narrative = build_narrative(spec.key, table, arguments)
        text_label = QLabel(
            f"<b>方法：</b>{narrative.method}<br><b>结果：</b>{narrative.result}")
        text_label.setWordWrap(True)
        text_label.setStyleSheet(
            "background: #f5f7fa; border: 1px solid #dde3ec; padding: 8px;")

        view = PivotView(table)
        layout.addWidget(text_label)
        layout.addWidget(view, stretch=1)

        tab_title = f"{spec.name} — {table.title}"
        self.tabs.addTab(host, tab_title)
        self.tabs.setCurrentWidget(host)
        self.status_label.setText(f"分析完成：{tab_title}")

    # ---- 最近文件 -------------------------------------------------
    def _refresh_recent_menu(self) -> None:
        self.recent_menu.clear()
        recent = self.settings.value(RECENT_KEY, []) or []
        if not recent:
            empty = QAction("（无）", self)
            empty.setEnabled(False)
            self.recent_menu.addAction(empty)
            return
        for path in recent:
            action = QAction(Path(path).name, self)
            action.setToolTip(path)
            action.triggered.connect(lambda checked=False, p=path: self._load_project(Path(p)))
            self.recent_menu.addAction(action)

    def _push_recent(self, path: str) -> None:
        recent = [p for p in (self.settings.value(RECENT_KEY, []) or []) if p != path]
        recent.insert(0, path)
        self.settings.setValue(RECENT_KEY, recent[:MAX_RECENT])
        self._refresh_recent_menu()

    # ---- 杂项 -----------------------------------------------------
    def _mark_dirty(self, *args) -> None:
        self._autosaver.mark_dirty()
        self._update_status()

    def _update_status(self) -> None:
        ds = self._current_dataset()
        if ds:
            self.status_label.setText(
                f"{ds.name} ｜ {ds.n_rows} 行 × {ds.n_cols} 列 ｜ 工程内 {len(self.project.datasets)} 张表")

    def _about(self) -> None:
        from .. import __version__

        QMessageBox.about(
            self, "关于 PaperLab",
            f"PaperLab {__version__}\n本地论文工作台：Origin 成图 + SPSS 统计的工作流等价实现。\n"
            "壳统一界面，元数据统一语义，内置引擎保底，Origin/SPSS 可选增强。")

    def closeEvent(self, event) -> None:
        self._autosaver.flush()
        super().closeEvent(event)


def _page_to_dict(page: Page) -> dict:
    import json

    return json.loads(page.to_json())


def _json_dumps(obj: dict) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False)


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG)
    win = MainWindow()
    win.show()
    return app.exec()
