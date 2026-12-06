"""报告顺序管理器 UI 测试：草稿同步、上移/下移/删除/清空、导出 docx。"""

from __future__ import annotations

import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QListWidget  # noqa: E402

from paperlab.report.assembler import ReportDraft  # noqa: E402
from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.procedures import ttest, descriptives  # noqa: E402,F401
from paperlab.stats.registry import get_procedure, run_procedure  # noqa: E402
from paperlab.ui.dialogs.report_manager import ReportManagerDialog  # noqa: E402

app = QApplication.instance() or QApplication([])


def _draft_with_three(ds) -> ReportDraft:
    draft = ReportDraft(title="管理器测试")
    for key, args in [
        ("descriptives", {"variables": ["score", "hours"]}),
        ("ttest_independent", {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2}),
    ]:
        spec = get_procedure(key)
        table = run_procedure(key, ds, args)
        draft.add_analysis(spec.key, spec.name, table, args)
    draft.add_paragraph("结论段落")
    return draft


class TestReportManager(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()
        self.draft = _draft_with_three(self.ds)
        self.dlg = ReportManagerDialog(self.draft)

    def test_list_matches_draft_items(self):
        # 3 个逻辑条目（空草稿占位项不出现，因为有内容）
        self.assertEqual(self.dlg._list.count(), len(self.draft.items))
        self.assertEqual(self.dlg._list.item(0).text(), self.draft.items[0].display_text)

    def test_empty_draft_shows_placeholder(self):
        empty = ReportDraft()
        dlg = ReportManagerDialog(empty)
        self.assertEqual(dlg._list.count(), 1)  # 仅占位项
        self.assertEqual(dlg._current_index(), -1)

    def test_move_up_down_reorders_and_keeps_selection(self):
        self.dlg._list.setCurrentRow(2)  # 选中结论段落
        self.dlg._move(-1)                # 上移
        self.assertEqual(self.draft.items[1].kind, "paragraph")
        # 被操作项保持选中（现在在第 1 行）
        self.assertEqual(self.dlg._list.currentRow(), 1)
        self.dlg._move(1)                 # 下移回去
        self.assertEqual(self.draft.items[2].kind, "paragraph")

    def test_remove_item(self):
        self.dlg._list.setCurrentRow(0)
        n = len(self.draft.items)
        self.dlg._remove()
        self.assertEqual(len(self.draft.items), n - 1)
        self.assertEqual(self.dlg._list.count(), n - 1)

    def test_title_edit_updates_draft(self):
        self.dlg._title_edit.setText("新标题")
        self.assertEqual(self.draft.title, "新标题")

    def test_export_docx_through_dialog(self, *_):
        """走对话框导出方法（mock 文件对话框返回临时路径）。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "ui_report.docx")
            with unittest.mock.patch(
                "paperlab.ui.dialogs.report_manager.QFileDialog.getSaveFileName",
                return_value=(target, "")):
                # 屏蔽完成提示框
                with unittest.mock.patch(
                    "paperlab.ui.dialogs.report_manager.QMessageBox.information"):
                    self.dlg._export_docx()
            self.assertTrue(Path(target).exists())
            self.assertGreater(Path(target).stat().st_size, 5000)

    def test_export_empty_blocked(self):
        empty_dlg = ReportManagerDialog(ReportDraft())
        with unittest.mock.patch(
            "paperlab.ui.dialogs.report_manager.QMessageBox.information") as info:
            empty_dlg._export_docx()
            info.assert_called_once()  # 弹"报告为空"，不产生文件


if __name__ == "__main__":
    unittest.main()
