"""主窗口分析闭环：分析菜单注册 9 过程，输出表标签页可创建并渲染。

对话框需要人工点击，这里直接调用输出方法与底层接线，验证非 UI 交互部分。
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from paperlab.app.main import MainWindow  # noqa: E402
from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.procedures import (  # noqa: E402,F401 导入即注册
    descriptives, ttest, anova,
)
from paperlab.stats.registry import all_procedures, get_procedure, run_procedure  # noqa: E402
from paperlab.ui.pivotview import PivotView  # noqa: E402
from paperlab.ui.worksheet import WorksheetView  # noqa: E402

app = QApplication.instance() or QApplication([])


def _pump(ms: int = 300) -> None:
    import time

    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


class TestMainWindowAnalysis(unittest.TestCase):
    def setUp(self):
        self.win = MainWindow()
        # 换成固定验证数据集
        ds = build_verify_dataset()
        self.win.project.datasets.clear()
        self.win.project.add_dataset(ds)
        self.win._rebuild_tabs()

    def test_analysis_menu_has_all_procedures(self):
        from PySide6.QtWidgets import QMenu

        analyze = next(m for m in self.win.menuBar().findChildren(QMenu)
                       if "分析" in m.title())
        actions = [a.text() for a in analyze.actions()]
        # 9 个 P0 过程全部进菜单，且每个带省略号表示弹对话框
        self.assertEqual(len(actions), len(all_procedures()))
        self.assertTrue(all(t.endswith("…") for t in actions))
        for spec in all_procedures():
            self.assertIn(spec.name + "…", actions)

    def test_show_procedure_output_adds_tab(self):
        spec = get_procedure("ttest_independent")
        args = {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2,
        }
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        before = self.win.tabs.count()

        self.win._show_procedure_output(spec, table, args)
        _pump()

        self.assertEqual(self.win.tabs.count(), before + 1)
        host = self.win.tabs.widget(self.win.tabs.currentIndex())
        self.assertNotIsInstance(host, WorksheetView)
        # 输出标签页内嵌一个 PivotView
        pivot = host.findChild(PivotView)
        self.assertIsNotNone(pivot)
        self.assertEqual(pivot.pivot_table.title, "独立样本检验")
        # 标签标题含过程名与表名
        self.assertIn("独立样本 T 检验", self.win.tabs.tabText(self.win.tabs.currentIndex()))

    def test_close_output_tab_does_not_touch_dataset(self):
        n_datasets = len(self.win.project.datasets)
        spec = get_procedure("descriptives")
        args = {"variables": ["score", "hours"]}
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        self.win._show_procedure_output(spec, table, args)
        output_index = self.win.tabs.currentIndex()

        self.win._close_tab(output_index)

        self.assertEqual(len(self.win.project.datasets), n_datasets)
        self.assertIsInstance(self.win.tabs.currentWidget(), WorksheetView)

    def test_worker_wired_end_to_end(self):
        """模拟对话框确认后的完整链路：worker 线程 -> 输出标签页。"""
        spec = get_procedure("one_way_anova")
        args = {"dependent": "score", "factor": "group", "post_hoc": "LSD"}
        ds = self.win.project.datasets[0]
        from paperlab.core.worker import StatsWorker

        worker = StatsWorker(self.win)
        worker.succeeded.connect(
            lambda k, table, a, s=spec: self.win._show_procedure_output(s, table, a))
        before = self.win.tabs.count()
        worker.start(spec.key, ds, args)
        _pump(800)

        self.assertFalse(worker.busy)
        self.assertEqual(self.win.tabs.count(), before + 1)
        self.assertIsNotNone(self.win.tabs.currentWidget().findChild(PivotView))


if __name__ == "__main__":
    unittest.main()
