"""IO 与工程文件测试：csv/txt 编码探测、xlsx、.pflab 往返。"""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from paperlab.core.dataset import ColumnMeta, Dataset
from paperlab.core.project import Project
from paperlab.io.readers import read_table, detect_delimiter
from paperlab.io.writers import export_dataset


class TestReaders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_detect_delimiter(self):
        self.assertEqual(detect_delimiter("a,b,c\n1,2,3"), ",")
        self.assertEqual(detect_delimiter("a\tb\tc\n1\t2\t3"), "\t")

    def test_csv_utf8_roundtrip(self):
        df = pd.DataFrame({"姓名": ["张三", "李四"], "分数": [90.5, 88]})
        path = self.dir / "data.csv"
        df.to_csv(path, index=False, encoding="utf-8-sig")
        ds = read_table(path)
        self.assertEqual(ds.columns, ["姓名", "分数"])
        self.assertEqual(ds.n_rows, 2)

    def test_txt_gbk_encoding(self):
        path = self.dir / "gbk.txt"
        path.write_bytes("城市,数值\n北京,1\n上海,2\n".encode("gb18030"))
        ds = read_table(path)
        self.assertEqual(ds.columns, ["城市", "数值"])
        self.assertEqual(ds.df.iloc[0, 0], "北京")

    def test_xlsx_roundtrip(self):
        ds = Dataset.from_dataframe(pd.DataFrame({"a": [1, 2], "b": [3.0, 4.0]}), "x")
        path = export_dataset(ds, self.dir / "out.xlsx")
        back = read_table(path)
        self.assertEqual(back.n_rows, 2)
        self.assertIn("a", back.columns)

    def test_export_csv_parquet(self):
        ds = Dataset.from_dataframe(pd.DataFrame({"a": [1, np.nan]}), "x")
        for ext in (".csv", ".parquet"):
            path = export_dataset(ds, self.dir / f"out{ext}")
            self.assertTrue(path.exists() and path.stat().st_size > 0)


class TestProject(unittest.TestCase):
    def test_pflab_roundtrip(self):
        df = pd.DataFrame({
            "gender": [1, 2, 1],
            "score": [80.0, 90.0, 70.0],
        })
        ds = Dataset.from_dataframe(df, "问卷数据")
        ds.meta("gender").value_labels = {1: "男", 2: "女"}
        ds.meta("gender").long_name = "性别"
        project = Project(datasets=[ds])

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.pflab"
            project.save(path)
            self.assertTrue(path.exists())
            loaded = Project.load(path)
            self.assertEqual(len(loaded.datasets), 1)
            back = loaded.datasets[0]
            self.assertEqual(back.name, "问卷数据")
            self.assertEqual(back.meta("gender").value_labels, {1: "男", 2: "女"})
            self.assertEqual(back.meta("gender").long_name, "性别")
            pd.testing.assert_frame_equal(back.df, df)


if __name__ == "__main__":
    unittest.main()
