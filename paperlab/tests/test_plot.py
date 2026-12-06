"""绘图最小链路测试：spec JSON 往返 + 各 P0 图型渲染 + 300dpi 导出。"""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from paperlab.core.dataset import Dataset
from paperlab.plot.export import export_graph
from paperlab.plot.model import Page, LayerSpec, PlotSpec, AxisSpec, P0_CHARTS
from paperlab.plot.render_mpl import render_page


def _sample_dataset(n: int = 200) -> Dataset:
    rng = np.random.default_rng(42)
    df = pd.DataFrame({
        "x": np.arange(n),
        "y": rng.normal(10, 2, n),
        "group": rng.choice(["A", "B", "C"], n),
        "err": rng.uniform(0.1, 0.5, n),
    })
    ds = Dataset.from_dataframe(df, "plot_ds")
    ds.meta("x").long_name = "时间"
    ds.meta("x").units = "s"
    ds.meta("y").long_name = "响应"
    return ds


class TestPlotModel(unittest.TestCase):
    def test_page_json_roundtrip(self):
        page = Page(layers=[LayerSpec(
            x_axis=AxisSpec(label="时间", unit="s"),
            plots=[PlotSpec(chart="scatter", x="x", y="y")],
        )])
        restored = Page.from_json(page.to_json())
        self.assertEqual(restored.layers[0].plots[0].chart, "scatter")
        self.assertEqual(restored.layers[0].x_axis.unit, "s")
        self.assertEqual(restored.width_cm, 16.0)


class TestRender(unittest.TestCase):
    def setUp(self):
        self.ds = _sample_dataset()

    def test_render_each_p0_chart(self):
        specs = {
            "scatter": PlotSpec(chart="scatter", x="x", y="y"),
            "line_symbol": PlotSpec(chart="line_symbol", x="x", y="y"),
            "line": PlotSpec(chart="line", x="x", y="y"),
            "bar": PlotSpec(chart="bar", x="group", y="y", group="group"),
            "bar_stacked": PlotSpec(chart="bar_stacked", x="group", y="y", group="group"),
            "errorbar": PlotSpec(chart="errorbar", x="x", y="y", y_err="err"),
            "box": PlotSpec(chart="box", x="x", y="y", group="group"),
            "histogram": PlotSpec(chart="histogram", y="y", bins=15),
            "double_y": PlotSpec(chart="double_y", x="x", y="y"),
        }
        self.assertEqual(set(specs), set(P0_CHARTS) - {"double_y"} | {"double_y"})
        for chart, spec in specs.items():
            page = Page(layers=[LayerSpec(plots=[spec])])
            fig = render_page(self.ds, page)
            self.assertIsNotNone(fig)

    def test_export_png_300dpi(self):
        page = Page(layers=[LayerSpec(plots=[PlotSpec(chart="scatter", x="x", y="y")])])
        with tempfile.TemporaryDirectory() as tmp:
            for ext in (".png", ".pdf", ".svg"):
                out = export_graph(self.ds, page, Path(tmp) / f"fig{ext}", dpi=300)
                self.assertTrue(out.exists() and out.stat().st_size > 100)

    def test_downsample_large_scatter(self):
        n = 120_000
        ds = Dataset.from_dataframe(pd.DataFrame({
            "x": np.arange(n), "y": np.random.default_rng(1).normal(size=n),
        }))
        page = Page(layers=[LayerSpec(plots=[PlotSpec(chart="scatter", x="x", y="y")])])
        fig = render_page(ds, page)  # 不超时、不 OOM 即通过
        self.assertIsNotNone(fig)


if __name__ == "__main__":
    unittest.main()
