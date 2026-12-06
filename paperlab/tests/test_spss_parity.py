"""M2 验收：固定数据集上，过程输出与 golden 参考值一致到 1e-4。

golden_values.json 由 scipy/statsmodels 独立路径计算固化；
tests/data/spss_verify.csv 可直接导入 SPSS 复跑做人工对表。
SPSS 字面结果回填后，本测试可扩展为字面比对。
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from paperlab.stats.golden import build_verify_dataset, DATA_DIR
from paperlab.stats.procedures import ttest, anova, correlation  # noqa: F401 注册
from paperlab.stats.registry import run_procedure

GOLDEN = json.loads((DATA_DIR / "golden_values.json").read_text(encoding="utf-8"))
TOL = 1e-4


def _num(cell):
    return float(cell.text)


class TestSPSSParity(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()

    def test_independent_t_matches_golden(self):
        ref = GOLDEN["independent_t_gender"]
        table = run_procedure("ttest_independent", self.ds, {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2,
        })
        row = table.rows[1]
        # 表头：[行名, Levene F, Levene p, t, df, p, 均值差, SE 差, CI下, CI上]
        self.assertAlmostEqual(_num(row[1]), ref["levene_F"], delta=TOL)
        self.assertAlmostEqual(_num(row[2]), ref["levene_p"], delta=TOL)
        self.assertAlmostEqual(_num(row[3]), ref["t"], delta=TOL)
        self.assertAlmostEqual(_num(row[4]), ref["df"], delta=TOL)
        self.assertAlmostEqual(_num(row[5]), ref["p"], delta=TOL)
        self.assertAlmostEqual(_num(row[6]), ref["mean_diff"], delta=TOL)
        # 95%CI 应包含均值差方向且不跨 0（显著时）
        ci_lo, ci_hi = _num(row[8]), _num(row[9])
        self.assertTrue(ci_lo <= ref["mean_diff"] <= ci_hi)
        self.assertGreater(ci_lo, 0.0)

    def test_anova_matches_golden(self):
        ref = GOLDEN["anova_group"]
        table = run_procedure("one_way_anova", self.ds, {
            "dependent": "score", "factor": "group", "post_hoc": "Tukey",
        })
        # 组间行：[标签, SS, df, MS, F, p]
        between = table.rows[1]
        self.assertAlmostEqual(_num(between[4]), ref["F"], delta=TOL)
        self.assertAlmostEqual(_num(between[5]), ref["p"], places=4)
        self.assertEqual(int(float(between[2].text)), ref["k"] - 1)

    def test_correlation_matches_golden(self):
        ref = GOLDEN["pearson_score_hours"]
        table = run_procedure("correlation", self.ds, {
            "variables": ["score", "hours"], "method": "Pearson",
        })
        # 第 1 数据行 score 对 hours 的单元格（去掉显著性上标）
        cell_text = table.rows[1][2].text.rstrip("*")
        self.assertAlmostEqual(float(cell_text), ref["r"], delta=TOL)

    def test_dataset_deterministic(self):
        """同种子重建的数据必须逐格一致，保证对表可复现。"""
        import pandas as pd

        other = build_verify_dataset()
        pd.testing.assert_frame_equal(self.ds.df, other.df)
        self.assertEqual(len(self.ds.df), GOLDEN["n"])


if __name__ == "__main__":
    unittest.main()
