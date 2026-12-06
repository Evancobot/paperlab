"""主窗口报告闭环：报告菜单、结果入报告、草稿累积与导出。"""

from __future__ import annotations

import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

from paperlab.app.main import MainWindow  # noqa: E402
from paperlab.bridge.word_com import WordNotAvailableError  # noqa: E402
from paperlab.report.assembler import ReportDraft  # noqa: E402
from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.procedures import ttest, descriptives  # noqa: E402,F401
from paperlab.stats.registry import all_procedures, get_procedure, run_procedure  # noqa: E402

app = QApplication.instance() or QApplication([])


class TestMainWindowReport(unittest.TestCase):
    def setUp(self):
        self.win = MainWindow()
        ds = build_verify_dataset()
        self.win.project.datasets.clear()
        self.win.project.add_dataset(ds)
        self.win._rebuild_tabs()
        # 每个用例用独立空草稿
        self.win.report_draft = ReportDraft(title="窗口报告测试")

    def _report_menu(self):
        return next(m for m in self.win.menuBar().findChildren(QMenu)
                    if "报告" in m.title())

    def test_report_menu_actions(self):
        actions = [a.text() for a in self._report_menu().actions()]
        for expected in ["报告顺序管理器…", "把当前结果加入报告",
                         "一键生成 Word 报告…", "一键生成 PDF 报告…"]:
            self.assertIn(expected, actions)

    def test_add_current_output_without_tab_warns(self):
        # 当前是数据表标签页，没有 analysis_context
        with unittest.mock.patch(
            "paperlab.app.main.QMessageBox.information") as info:
            self.win._add_current_output_to_report()
            info.assert_called_once()
        self.assertEqual(len(self.win.report_draft.items), 0)

    def test_analysis_output_join_report_and_repeat_guard(self):
        spec = get_procedure("ttest_independent")
        args = {"test_variable": "score", "group_variable": "gender",
                "group_1": 1, "group_2": 2}
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        self.win._show_procedure_output(spec, table, args)
        self.assertEqual(len(self.win.report_draft.items), 0)

        # 菜单方式加入（独立入口，不影响输出页按钮）
        self.win._add_current_output_to_report()
        self.assertEqual(len(self.win.report_draft.items), 1)
        item = self.win.report_draft.items[0]
        self.assertEqual(item.payload.spec_key, "ttest_independent")
        self.assertTrue(item.payload.narrative.result)

        # 输出页按钮点击一次后禁用，防止在该页重复加入
        from PySide6.QtWidgets import QPushButton

        host = self.win.tabs.currentWidget()
        btn = host.findChild(QPushButton)
        self.assertTrue(btn.isEnabled())
        btn.click()
        self.assertFalse(btn.isEnabled())
        self.assertEqual(btn.text(), "已加入报告")

    def test_manager_dialog_uses_same_draft_singleton(self):
        # 先加入一项，再开管理器，管理器应持有同一草稿
        spec = get_procedure("descriptives")
        args = {"variables": ["score", "hours"]}
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        self.win.report_draft.add_analysis(spec.key, spec.name, table, args)

        with unittest.mock.patch(
            "paperlab.app.main.ReportManagerDialog") as MockDlg:
            MockDlg.return_value.exec.return_value = None
            self.win._open_report_manager()
            passed_draft = MockDlg.call_args[0][0]
            self.assertIs(passed_draft, self.win.report_draft)

    def test_quick_export_docx(self):
        spec = get_procedure("ttest_independent")
        args = {"test_variable": "score", "group_variable": "gender",
                "group_1": 1, "group_2": 2}
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        self.win.report_draft.add_analysis(spec.key, spec.name, table, args)
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "win.docx")
            with unittest.mock.patch(
                "paperlab.app.main.QFileDialog.getSaveFileName",
                return_value=(target, "")):
                with unittest.mock.patch(
                    "paperlab.app.main.QMessageBox.information"):
                    self.win._quick_export_docx()
            self.assertTrue(Path(target).exists())

    def test_quick_export_pdf_degrades_when_word_absent(self):
        spec = get_procedure("descriptives")
        args = {"variables": ["score"]}
        table = run_procedure(spec.key, self.win.project.datasets[0], args)
        self.win.report_draft.add_analysis(spec.key, spec.name, table, args)
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "win.pdf")

            def _fake_export_pdf(self, pdf_path):
                # 模拟真实降级：docx 先落盘，再因 Word 缺失抛异常
                docx = Path(pdf_path).with_suffix(".docx")
                self.export_docx(docx)
                raise WordNotAvailableError("pywin32 未安装")

            with unittest.mock.patch(
                "paperlab.app.main.QFileDialog.getSaveFileName",
                return_value=(target, "")):
                with unittest.mock.patch.object(
                    ReportDraft, "export_pdf", _fake_export_pdf):
                    with unittest.mock.patch(
                        "paperlab.app.main.QMessageBox.warning") as warn:
                        self.win._quick_export_pdf()
                        warn.assert_called_once()
            # docx 降级产物仍在
            self.assertTrue((Path(tmp) / "win.docx").exists())

    def test_export_blocked_when_draft_empty(self):
        with unittest.mock.patch(
            "paperlab.app.main.QMessageBox.information") as info:
            self.win._quick_export_docx()
            info.assert_called_once()
            self.win._quick_export_pdf()
            self.assertEqual(info.call_count, 2)


if __name__ == "__main__":
    unittest.main()
