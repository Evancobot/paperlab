"""正态性检验测试：Shapiro-Wilk / K-S 与 scipy 直接计算交叉验证，并覆盖边界样本量。"""

import unittest

import numpy as np
import pandas as pd
from scipy import stats

from paperlab.core.dataset import Dataset
from paperlab.stats.procedures import normality as norm_mod  # noqa: F401 触发注册
from paperlab.stats.registry import all_procedures, run_procedure
from paperlab.stats.narrative import build_narrative


def _dataset() -> Dataset:
    rng = np.random.default_rng(456)
    df = pd.DataFrame({
        "normal": rng.normal(50, 8, 120),
        "skewed": rng.exponential(5, 120),
    })
    return Dataset.from_dataframe(df, "norm_ds")


class TestNormality(unittest.TestCase):
    def test_registered(self):
        self.assertIn("normality", {p.key for p in all_procedures()})

    def test_matches_scipy(self):
        ds = _dataset()
        table = run_procedure("normality", ds, {"variables": ["normal", "skewed"]})
        # 表头 + 两个变量行
        self.assertEqual(len(table.rows), 3)

        for i, col in enumerate(["normal", "skewed"], start=1):
            values = ds.df[col].to_numpy()
            n = len(values)
            sw_stat, sw_p = stats.shapiro(values)
            mu, sigma = values.mean(), values.std(ddof=1)
            ks_stat, ks_p = stats.kstest(
                values, lambda x: stats.norm.cdf(x, mu, sigma))

            row = table.rows[i]
            self.assertEqual(row[0].text, col)
            self.assertEqual(int(row[1].text), n)
            # Shapiro-Wilk 列：统计量 / df / p
            self.assertAlmostEqual(float(row[2].text), sw_stat, places=4)
            self.assertEqual(int(row[3].text), n)
            self.assertAlmostEqual(float(row[4].text), sw_p, places=4)
            # K-S 列：统计量 / df / p
            self.assertAlmostEqual(float(row[5].text), ks_stat, places=4)
            self.assertEqual(int(row[6].text), n)
            self.assertAlmostEqual(float(row[7].text), ks_p, places=4)

    def test_small_sample_shapiro_dashed(self):
        """N<3 时 Shapiro-Wilk 不适用，以“—”标注，K-S 仍出结果。"""
        ds = Dataset.from_dataframe(
            pd.DataFrame({"tiny": [1.0, 2.0]}), "tiny_ds")
        table = run_procedure("normality", ds, {"variables": ["tiny"]})
        row = table.rows[1]
        self.assertEqual(row[2].text, "—")
        self.assertEqual(row[3].text, "—")
        self.assertEqual(row[4].text, "—")
        # K-S 不受影响
        self.assertNotEqual(row[5].text, "—")
        tiny = np.array([1.0, 2.0])
        mu, sigma = tiny.mean(), tiny.std(ddof=1)
        self.assertAlmostEqual(
            float(row[7].text),
            stats.kstest(tiny, lambda x: stats.norm.cdf(x, mu, sigma))[1],
            places=4)

    def test_large_sample_shapiro_dashed(self):
        """N>5000 超出 Shapiro-Wilk 上限，以“—”标注。"""
        rng = np.random.default_rng(1)
        ds = Dataset.from_dataframe(
            pd.DataFrame({"big": rng.normal(0, 1, 5001)}), "big_ds")
        table = run_procedure("normality", ds, {"variables": ["big"]})
        row = table.rows[1]
        self.assertEqual(row[2].text, "—")
        self.assertNotEqual(row[5].text, "—")

    def test_narrative(self):
        ds = _dataset()
        args = {"variables": ["normal", "skewed"]}
        table = run_procedure("normality", ds, args)
        narrative = build_narrative("normality", table, args)
        self.assertTrue(narrative.method.strip())
        self.assertTrue(narrative.result.endswith("。"))
        self.assertIn("normal", narrative.result)
        self.assertIn("skewed", narrative.result)
        # 结论二选一，且引用了两个检验的 p 值
        self.assertIn("正态性", narrative.result)
        self.assertIn("Shapiro-Wilk p", narrative.result)
        self.assertIn("K-S p", narrative.result)

    def test_narrative_handles_dashed_shapiro(self):
        ds = Dataset.from_dataframe(pd.DataFrame({"tiny": [1.0, 2.0]}), "tiny_ds")
        args = {"variables": ["tiny"]}
        table = run_procedure("normality", ds, args)
        narrative = build_narrative("normality", table, args)
        self.assertIn("K-S p", narrative.result)
        self.assertTrue(narrative.result.endswith("。"))


if __name__ == "__main__":
    unittest.main()
