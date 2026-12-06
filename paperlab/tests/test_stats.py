"""统计过程测试：描述统计、三种 t 检验，与 scipy 直接计算交叉验证。"""

import unittest

import numpy as np
import pandas as pd
from scipy import stats

from paperlab.core.dataset import Dataset
from paperlab.stats.procedures import descriptives as desc_mod  # noqa: F401  触发注册
from paperlab.stats.procedures import ttest as ttest_mod  # noqa: F401
from paperlab.stats.registry import run_procedure, all_procedures


def _dataset() -> Dataset:
    rng = np.random.default_rng(123)
    df = pd.DataFrame({
        "score": rng.normal(75, 10, 100),
        "group": rng.choice([1, 2], 100),
        "pre": rng.normal(60, 8, 100),
        "post": rng.normal(65, 8, 100),
    })
    return Dataset.from_dataframe(df, "stat_ds")


class TestRegistry(unittest.TestCase):
    def test_procedures_registered(self):
        keys = {p.key for p in all_procedures()}
        self.assertIn("descriptives", keys)
        self.assertIn("ttest_independent", keys)
        self.assertIn("ttest_one_sample", keys)
        self.assertIn("ttest_paired", keys)


class TestDescriptives(unittest.TestCase):
    def test_matches_pandas(self):
        ds = _dataset()
        table = run_procedure("descriptives", ds, {"variables": ["score"]})
        s = ds.df["score"]
        row = table.rows[1]
        self.assertEqual(row[0].text, "score")
        self.assertEqual(int(row[1].text), s.count())
        self.assertAlmostEqual(float(row[3].text), s.mean(), places=4)
        self.assertAlmostEqual(float(row[4].text), s.std(ddof=1), places=4)


class TestTTests(unittest.TestCase):
    def test_independent_matches_scipy(self):
        ds = _dataset()
        table = run_procedure("ttest_independent", ds, {
            "test_variable": "score", "group_variable": "group",
            "group_1": 1, "group_2": 2,
        })
        a = ds.df.loc[ds.df.group == 1, "score"].to_numpy()
        b = ds.df.loc[ds.df.group == 2, "score"].to_numpy()
        lev_f, lev_p = stats.levene(a, b, center="median")
        t_ref, p_ref = stats.ttest_ind(a, b, equal_var=lev_p >= 0.05)

        row = table.rows[1]
        self.assertAlmostEqual(float(row[1].text), lev_f, places=4)
        self.assertAlmostEqual(float(row[2].text), lev_p, places=4)
        self.assertAlmostEqual(float(row[3].text), t_ref, places=4)
        self.assertAlmostEqual(float(row[5].text), p_ref, places=4)

    def test_one_sample(self):
        ds = _dataset()
        table = run_procedure("ttest_one_sample", ds,
                              {"variable": "score", "test_value": 70})
        t_ref, p_ref = stats.ttest_1samp(ds.df["score"], 70)
        row = table.rows[1]
        self.assertAlmostEqual(float(row[4].text), t_ref, places=4)
        self.assertAlmostEqual(float(row[6].text), p_ref, places=4)

    def test_paired(self):
        ds = _dataset()
        table = run_procedure("ttest_paired", ds,
                              {"variable_1": "pre", "variable_2": "post"})
        t_ref, p_ref = stats.ttest_rel(ds.df["pre"], ds.df["post"])
        row = table.rows[1]
        self.assertAlmostEqual(float(row[4].text), t_ref, places=4)
        self.assertAlmostEqual(float(row[6].text), p_ref, places=4)


if __name__ == "__main__":
    unittest.main()
