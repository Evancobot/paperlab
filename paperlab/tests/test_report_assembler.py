"""报告编排测试：草稿收集、顺序调整、导出 docx 内容完整。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from paperlab.report.assembler import (
    ReportDraft, ITEM_ANALYSIS, ITEM_FIGURE, ITEM_HEADING, ITEM_PARAGRAPH,
)
from paperlab.report.builder import Report
from paperlab.stats.golden import build_verify_dataset
from paperlab.stats.procedures import (  # noqa: F401 导入即注册
    descriptives, ttest, anova,
)
from paperlab.stats.registry import get_procedure, run_procedure


def _make_png(path: Path, seed: int = 0) -> Path:
    """生成一张最小合法 PNG 供图片块使用；seed 不同则字节不同，避免 docx 去重。"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3, 2), dpi=100)
    ax.plot([0, 1, 2], [1 + seed, 3 - seed, 2 + seed])
    ax.set_title(f"fig {seed}")
    fig.savefig(path)
    plt.close(fig)
    return path


class TestReportDraft(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()
        self.draft = ReportDraft(title="论文结果")

    def _analysis_args(self):
        spec = get_procedure("ttest_independent")
        args = {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2,
        }
        table = run_procedure(spec.key, self.ds, args)
        return spec, table, args

    def test_add_analysis_carries_narrative_and_table(self):
        spec, table, args = self._analysis_args()
        item = self.draft.add_analysis(spec.key, spec.name, table, args)
        self.assertEqual(item.kind, ITEM_ANALYSIS)
        self.assertEqual(self.draft.count(ITEM_ANALYSIS), 1)
        payload = item.payload
        # narrative 已在加入时生成，方法/结果非空
        self.assertTrue(payload.narrative.method)
        self.assertTrue(payload.narrative.result)
        self.assertIs(payload.table, table)

    def test_ordering_move_up_down_remove(self):
        self.draft.add_heading("一、描述")
        self.draft.add_heading("二、推断")
        self.draft.add_heading("三、结论")
        self.assertEqual([i.payload for i in self.draft.items],
                         ["一、描述", "二、推断", "三、结论"])
        # 第三项上移
        self.draft.move_up(2)
        self.assertEqual([i.payload for i in self.draft.items],
                         ["一、描述", "三、结论", "二、推断"])
        # 第二项下移（边界：最后一项下移不动）
        self.draft.move_down(2)
        self.assertEqual([i.payload for i in self.draft.items],
                         ["一、描述", "三、结论", "二、推断"])
        # 删除中间项
        self.draft.remove(1)
        self.assertEqual([i.payload for i in self.draft.items],
                         ["一、描述", "二、推断"])
        # 越界移动不报错
        self.draft.move_up(0)
        self.draft.move_down(99)

    def test_to_report_expands_analysis_into_three_blocks(self):
        spec, table, args = self._analysis_args()
        self.draft.add_heading("统计分析")
        self.draft.add_analysis(spec.key, spec.name, table, args)
        report = self.draft.to_report()
        self.assertIsInstance(report, Report)
        kinds = [b.kind for b in report.blocks]
        # 标题 + 方法段 + 结果段 + 表
        self.assertEqual(kinds, ["heading", "paragraph", "paragraph", "table"])
        method_block = report.blocks[1]
        self.assertIn("方法：", method_block.content)
        self.assertIn("独立样本", method_block.content)

    def test_figure_and_paragraph_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            png = _make_png(Path(tmp) / "fig.png")
            self.draft.add_figure(png, "图1 得分分布")
            self.draft.add_paragraph("综上，差异显著。")
            report = self.draft.to_report()
            self.assertEqual([b.kind for b in report.blocks], ["image", "paragraph"])
            self.assertEqual(report.blocks[0].caption, "图1 得分分布")
            self.assertEqual(self.draft.items[0].kind, ITEM_FIGURE)
            self.assertEqual(self.draft.items[1].kind, ITEM_PARAGRAPH)

    def test_export_docx_contains_table_and_narrative(self):
        spec, table, args = self._analysis_args()
        self.draft.add_analysis(spec.key, spec.name, table, args)
        with tempfile.TemporaryDirectory() as tmp:
            out = self.draft.export_docx(Path(tmp) / "report.docx")
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 5000)  # 含真实表格，非空壳
            # docx 可被 python-docx 重新读取，表格数与段落数正确
            from docx import Document

            doc = Document(str(out))
            self.assertEqual(len(doc.tables), 1)
            full_text = "\n".join(p.text for p in doc.paragraphs)
            self.assertIn("方法：", full_text)
            self.assertIn("结果：", full_text)
            self.assertIn("独立样本", full_text)

    def test_full_workflow_three_tables_two_figures(self):
        """M3 验收场景：方法段 + 三张表 + 两张图，一个 docx 全装下。"""
        with tempfile.TemporaryDirectory() as tmp:
            self.draft.add_heading("结果")
            # 三张统计表
            for key, args in [
                ("descriptives", {"variables": ["score", "hours"]}),
                ("ttest_independent", {
                    "test_variable": "score", "group_variable": "gender",
                    "group_1": 1, "group_2": 2}),
                ("one_way_anova", {
                    "dependent": "score", "factor": "group", "post_hoc": "LSD"}),
            ]:
                spec = get_procedure(key)
                table = run_procedure(key, self.ds, args)
                self.draft.add_analysis(spec.key, spec.name, table, args)
            # 两张图（内容不同，避免 docx 同哈希去重）
            for i in range(2):
                png = _make_png(Path(tmp) / f"fig{i}.png", seed=i)
                self.draft.add_figure(png, f"图{i+1}")
            out = self.draft.export_docx(Path(tmp) / "thesis.docx")
            from docx import Document

            doc = Document(str(out))
            self.assertEqual(len(doc.tables), 3)          # 三张表
            # 图片关系数 = 2
            images = [r for r in doc.part.rels.values() if "image" in r.reltype]
            self.assertEqual(len(images), 2)
            text = "\n".join(p.text for p in doc.paragraphs)
            self.assertEqual(text.count("方法："), 3)     # 三段方法
            self.assertEqual(text.count("结果："), 3)


if __name__ == "__main__":
    unittest.main()
