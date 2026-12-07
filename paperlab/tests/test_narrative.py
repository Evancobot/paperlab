"""narrative 文字解读测试：全部注册过程都要产出非空"方法/结果"段落。

重点守住 PivotTable 行列索引约定——过程表结构调整时这里会先失败。
"""

from __future__ import annotations

import re
import unittest

from paperlab.stats.golden import build_verify_dataset
from paperlab.stats.procedures import (  # noqa: F401 导入即注册
    descriptives, frequencies, crosstab, ttest, anova, correlation, regression,
    normality,
)
from paperlab.stats.registry import run_procedure
from paperlab.stats.narrative import build_narrative, Narrative

# (过程 key, 过程参数) 覆盖全部注册过程
CASES = [
    ("descriptives", {"variables": ["score", "hours"]}),
    ("frequencies", {"variable": "group"}),
    ("crosstab", {"row_variable": "gender", "col_variable": "group"}),
    ("ttest_independent", {
        "test_variable": "score", "group_variable": "gender",
        "group_1": 1, "group_2": 2,
    }),
    ("ttest_one_sample", {"variable": "score", "test_value": 70}),
    ("ttest_paired", {"variable_1": "hours", "variable_2": "score"}),
    ("one_way_anova", {
        "dependent": "score", "factor": "group", "post_hoc": "LSD",
    }),
    ("correlation", {"variables": ["score", "hours"], "method": "Pearson"}),
    ("linear_regression", {
        "dependent": "score", "independents": ["hours", "satisfaction"],
    }),
    ("normality", {"variables": ["score", "hours"]}),
]


class TestNarrative(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()

    def test_all_procedures_have_handler_and_narrative(self):
        for key, args in CASES:
            with self.subTest(key=key):
                table = run_procedure(key, self.ds, args)
                narrative = build_narrative(key, table, args)
                self.assertIsInstance(narrative, Narrative)
                self.assertTrue(narrative.method.strip(), f"{key} 方法段为空")
                self.assertTrue(narrative.result.strip(), f"{key} 结果段为空")
                # 段落必须是完整句子（以句号结尾）
                self.assertTrue(narrative.result.endswith("。"),
                                f"{key} 结果段缺少句末句号：{narrative.result}")

    def test_independent_t_narrative_numbers(self):
        args = dict(CASES[3][1])
        table = run_procedure("ttest_independent", self.ds, args)
        text = build_narrative("ttest_independent", table, args).result
        # t(118)=3.2444 形式，df 为整数时不带 .0
        self.assertRegex(text, r"t\(118\)=\d+\.\d{4}")
        self.assertIn("Levene", text)
        self.assertIn("p=", text)

    def test_anova_narrative_numbers(self):
        args = dict(CASES[6][1])
        table = run_procedure("one_way_anova", self.ds, args)
        text = build_narrative("one_way_anova", table, args).result
        # F(2, 117)=...，组间 df=2、组内 df=117
        self.assertRegex(text, r"F\(2, 117\)=\d+\.\d{4}")

    def test_regression_narrative_rows_aligned(self):
        """回归表 rows[3] 是 ANOVA 表头，叙述必须取 rows[4] 回归行。"""
        args = dict(CASES[8][1])
        table = run_procedure("linear_regression", self.ds, args)
        text = build_narrative("linear_regression", table, args).result
        self.assertIn("R²=", text)
        self.assertIn("N=120", text)
        # F(2, 117)：2 个自变量
        self.assertRegex(text, r"F\(2, \d+\)=")

    def test_correlation_narrative_pair_names(self):
        args = dict(CASES[7][1])
        table = run_procedure("correlation", self.ds, args)
        text = build_narrative("correlation", table, args).result
        self.assertIn("score", text)
        self.assertIn("hours", text)
        self.assertRegex(text, r"r=-?\d+\.\d{4}")

    def test_crosstab_narrative_chi_square(self):
        args = dict(CASES[2][1])
        table = run_procedure("crosstab", self.ds, args)
        text = build_narrative("crosstab", table, args).result
        self.assertIn("Pearson", text)
        self.assertIn("p=", text)

    def test_small_p_verbalized(self):
        """ANOVA 整体显著且 p 可能 <0.001，此时必须出现 <0.001 而非 0.0000。"""
        args = dict(CASES[6][1])
        table = run_procedure("one_way_anova", self.ds, args)
        p_text = table.rows[1][5].text
        narrative = build_narrative("one_way_anova", table, args).result
        if float(p_text) < 0.001:
            self.assertIn("<0.001", narrative)
            self.assertNotIn("p=0.0000", narrative)

    def test_unknown_key_fallback(self):
        table = run_procedure("descriptives", self.ds, {"variables": ["score"]})
        narrative = build_narrative("not_a_real_key", table, {})
        self.assertIn("参照输出表", narrative.result)


if __name__ == "__main__":
    unittest.main()
