"""数据核心测试：ColumnMeta 序列化、Dataset 列操作、缺失值、值标签。"""

import unittest

import numpy as np
import pandas as pd

from paperlab.core.dataset import (
    ColumnMeta, Dataset, DTYPE_INT, DTYPE_STR,
    MEASURE_NOMINAL, MEASURE_SCALE,
)


class TestColumnMeta(unittest.TestCase):
    def test_roundtrip_dict(self):
        meta = ColumnMeta(
            name="gender", long_name="性别", dtype=DTYPE_INT,
            measure=MEASURE_NOMINAL, value_labels={1: "男", 2: "女"},
            missing=[9], comment="问卷第 3 题",
        )
        restored = ColumnMeta.from_dict(meta.to_dict())
        self.assertEqual(restored.name, "gender")
        self.assertEqual(restored.value_labels, {1: "男", 2: "女"})
        self.assertEqual(restored.missing, [9])

    def test_axis_title(self):
        meta = ColumnMeta(name="h", long_name="身高", units="cm")
        self.assertEqual(meta.axis_title(), "身高 (cm)")
        meta.units = ""
        self.assertEqual(meta.axis_title(), "身高")
        meta.long_name = ""
        self.assertEqual(meta.axis_title(), "h")

    def test_label_for(self):
        meta = ColumnMeta(name="g", value_labels={1: "男", 2: "女"})
        self.assertEqual(meta.label_for(1), "男")
        self.assertEqual(meta.label_for(1.0), "男")  # 浮点键回退整数键
        self.assertEqual(meta.label_for(9), "9")


class TestDataset(unittest.TestCase):
    def _make(self) -> Dataset:
        df = pd.DataFrame({
            "id": [1, 2, 3, 4],
            "score": [88.5, 92.0, np.nan, 70.0],
            "gender": [1, 2, 1, 2],
        })
        return Dataset.from_dataframe(df, "t1")

    def test_default_meta_inferred(self):
        ds = self._make()
        self.assertEqual(ds.meta("id").dtype, DTYPE_INT)
        self.assertEqual(ds.meta("gender").measure, MEASURE_SCALE)
        self.assertEqual(ds.meta("score").dtype, "float")

    def test_add_remove_rename(self):
        ds = self._make()
        ds.add_column("new", [1, 2, 3, 4])
        self.assertIn("new", ds.columns)
        ds.rename_column("new", "renamed")
        self.assertIn("renamed", ds.columns)
        ds.remove_column("renamed")
        self.assertNotIn("renamed", ds.columns)

    def test_unique_name(self):
        ds = self._make()
        ds.add_column("id")
        self.assertEqual(ds.columns[-1], "id1")

    def test_missing_mask_and_analysis_frame(self):
        ds = self._make()
        ds.meta("gender").missing = [2]
        mask = ds.missing_mask("gender")
        self.assertTrue(mask.tolist() == [False, True, False, True])
        frame = ds.analysis_frame()
        self.assertTrue(np.isnan(frame.loc[1, "gender"]))

    def test_masked_column_excluded(self):
        ds = self._make()
        ds.meta("id").mask = True
        self.assertNotIn("id", ds.analysis_frame().columns)

    def test_query(self):
        ds = self._make()
        sub = ds.query("score > 80")
        self.assertEqual(sub.n_rows, 2)
        self.assertEqual(sub.n_cols, ds.n_cols)


if __name__ == "__main__":
    unittest.main()
