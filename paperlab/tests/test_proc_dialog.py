"""schema 对话框测试：5 种 ParamSpec 类型的控件生成、取值与必填校验。"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox,
)

from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.procedures import (  # noqa: E402,F401 导入即注册
    descriptives, ttest, anova, crosstab,
)
from paperlab.stats.registry import all_procedures, get_procedure  # noqa: E402
from paperlab.ui.dialogs.proc_dialog import ProcedureDialog, _ColumnMultiSelect  # noqa: E402

app = QApplication.instance() or QApplication([])


class TestProcedureDialog(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()

    def test_every_registered_procedure_builds_dialog(self):
        """9 个过程的 schema 都要能无异常生成对话框。"""
        for spec in all_procedures():
            with self.subTest(key=spec.key):
                dlg = ProcedureDialog(spec, self.ds)
                # 每个参数都生成了控件
                self.assertEqual(set(dlg._widgets), {p.key for p in spec.params})

    def test_column_widget_uses_data_not_display(self):
        """单列下拉 currentData 必须是原始列名，而非"长名（短名）"展示串。"""
        spec = get_procedure("crosstab")
        dlg = ProcedureDialog(spec, self.ds)
        row_combo = dlg._widgets["row_variable"]
        self.assertIsInstance(row_combo, QComboBox)
        # 首项 data 是真实列名
        self.assertEqual(row_combo.itemData(0), self.ds.df.columns[0])
        args = dlg.collect_arguments()
        self.assertIn(args["row_variable"], set(self.ds.df.columns))
        self.assertIn(args["col_variable"], set(self.ds.df.columns))

    def test_columns_multi_select(self):
        spec = get_procedure("descriptives")
        dlg = ProcedureDialog(spec, self.ds)
        multi: _ColumnMultiSelect = dlg._widgets["variables"]
        # 勾选 score、hours 两列
        for i in range(multi.count()):
            from PySide6.QtCore import Qt

            if multi.item(i).text() in ("score", "hours"):
                multi.item(i).setCheckState(Qt.Checked)
        args = dlg.collect_arguments()
        self.assertEqual(args["variables"], ["score", "hours"])

    def test_columns_required_validation(self):
        spec = get_procedure("descriptives")
        dlg = ProcedureDialog(spec, self.ds)
        # 未勾选任何列 -> ValueError
        with self.assertRaises(ValueError):
            dlg.collect_arguments()

    def test_number_returns_int_for_whole_values(self):
        """分组值 1/2 是整数参数，取值应为 int 才能与数据集比较。"""
        spec = get_procedure("ttest_independent")
        dlg = ProcedureDialog(spec, self.ds)
        spin = dlg._widgets["group_1"]
        self.assertIsInstance(spin, QDoubleSpinBox)
        spin.setValue(1.0)
        args = dlg.collect_arguments()
        self.assertEqual(args["group_1"], 1)
        self.assertIsInstance(args["group_1"], int)

    def test_choice_default_and_value(self):
        spec = get_procedure("one_way_anova")
        dlg = ProcedureDialog(spec, self.ds)
        combo = dlg._widgets["post_hoc"]
        self.assertIsInstance(combo, QComboBox)
        self.assertEqual(combo.currentText(), "LSD")  # schema 默认值
        combo.setCurrentText("Tukey")
        self.assertEqual(dlg.collect_arguments()["post_hoc"], "Tukey")

    def test_bool_widget(self):
        from paperlab.stats.registry import (
            ParamSpec, PARAM_BOOL, ProcedureSpec,
        )

        spec = ProcedureSpec(
            key="fake_bool", name="布尔测试",
            params=[ParamSpec("flag", "开关", PARAM_BOOL, default=False)],
            func=lambda ds, args: None,
        )
        dlg = ProcedureDialog(spec, self.ds)
        check = dlg._widgets["flag"]
        self.assertIsInstance(check, QCheckBox)
        self.assertFalse(dlg.collect_arguments()["flag"])
        check.setChecked(True)
        self.assertTrue(dlg.collect_arguments()["flag"])

    def test_dialog_arguments_run_end_to_end(self):
        """对话框收集的参数能直接驱动 run_procedure 产出 PivotTable。"""
        from paperlab.stats.registry import run_procedure

        spec = get_procedure("ttest_independent")
        dlg = ProcedureDialog(spec, self.ds)
        dlg._widgets["test_variable"].setCurrentText(
            dlg._column_display("score"))
        dlg._widgets["group_variable"].setCurrentText(
            dlg._column_display("gender"))
        dlg._widgets["group_1"].setValue(1)
        dlg._widgets["group_2"].setValue(2)
        args = dlg.collect_arguments()
        table = run_procedure("ttest_independent", self.ds, args)
        self.assertEqual(table.title, "独立样本检验")
        self.assertEqual(len(table.rows), 2)


if __name__ == "__main__":
    unittest.main()
