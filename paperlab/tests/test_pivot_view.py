"""PivotView 渲染测试：合并单元格、表头上标、脚注、TSV 复制。

无显示环境用 QT_QPA_PLATFORM=offscreen 跑。
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.pivot import PivotCell, PivotTable  # noqa: E402
from paperlab.stats.procedures import (  # noqa: E401,F401 导入即注册
    anova, correlation, ttest,
)
from paperlab.stats.registry import run_procedure  # noqa: E402
from paperlab.ui.pivotview import PivotView, _rich_text  # noqa: E402

app = QApplication.instance() or QApplication([])


def _sample_table() -> PivotTable:
    table = PivotTable(title="测试表")
    table.add_row([PivotCell(text=h, is_header=True) for h in ["变量", "值", "备注"]])
    table.add_row([
        PivotCell(text="相关系数"),
        PivotCell(text="0.8123**"),
        PivotCell(text="", colspan=1, footnote_marks=["a"]),
    ])
    table.add_row([
        PivotCell(text="合并行", rowspan=2),
        PivotCell(text="1"),
        PivotCell(text="x"),
    ])
    # 被 rowspan 并入的首列留 None（PivotTable 约定）
    table.add_row([None, PivotCell(text="2"), PivotCell(text="y")])
    table.add_footnote("脚注 a：示例。")
    return table


class TestPivotView(unittest.TestCase):
    def test_render_synthetic_table(self):
        view = PivotView(_sample_table())
        grid = view._grid
        self.assertEqual(grid.rowCount(), 4)
        self.assertEqual(grid.columnCount(), 3)
        self.assertEqual(view._title.text(), "测试表")
        # 脚注区未被隐藏且包含内容（父窗口未 show 时 isVisible 恒 False）
        self.assertFalse(view._footnotes.isHidden())
        self.assertIn("脚注 a", view._footnotes.text())
        # 表头单元格加粗 + 底色
        header_item = grid.item(0, 0)
        self.assertTrue(header_item.font().bold())
        # 显著性双星转上标富文本
        self.assertIn("<sup>**</sup>", _rich_text(PivotCell(text="0.8123**")))
        # footnote_marks 转上标
        marked = _rich_text(PivotCell(text="x", footnote_marks=["a"]))
        self.assertIn("<sup>a</sup>", marked)

    def test_rowspan_calls_set_span(self):
        view = PivotView(_sample_table())
        # 第 3 行（0 基）首列 rowspan=2，QTableWidget 应记录 span
        self.assertEqual(view._grid.rowSpan(3, 0), 2)
        self.assertEqual(view._grid.columnSpan(3, 0), 1)

    def test_render_real_procedure_outputs(self):
        """9 过程里挑 3 个代表性输出，确保真实表结构不炸渲染。"""
        ds = build_verify_dataset()
        cases = [
            ("ttest_independent", {
                "test_variable": "score", "group_variable": "gender",
                "group_1": 1, "group_2": 2,
            }),
            ("one_way_anova", {
                "dependent": "score", "factor": "group", "post_hoc": "LSD",
            }),
            ("correlation", {"variables": ["score", "hours"], "method": "Pearson"}),
        ]
        for key, args in cases:
            with self.subTest(key=key):
                table = run_procedure(key, ds, args)
                view = PivotView(table)
                self.assertEqual(view._grid.rowCount(), len(table.rows))
                self.assertEqual(view._grid.columnCount(), table.n_cols)
                self.assertTrue(view._title.text())

    def test_copy_selected_tsv(self):
        view = PivotView(_sample_table())
        grid = view._grid
        grid.selectAll()
        view.copy_selected()
        text = QApplication.clipboard().text()
        # TSV 首行是表头原文（无富文本标签）
        self.assertTrue(text.startswith("变量\t值\t备注"))
        # 复制的是原始文本，不含 <sup>
        self.assertNotIn("<sup>", text)
        self.assertIn("0.8123**", text)

    def test_empty_footnotes_hidden(self):
        table = PivotTable(title="无脚注表")
        table.add_row([PivotCell(text="a"), PivotCell(text="b")])
        view = PivotView(table)
        self.assertTrue(view._footnotes.isHidden())


if __name__ == "__main__":
    unittest.main()
