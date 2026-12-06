"""最小链路冒烟：CSV -> Dataset -> matplotlib -> 300 dpi PNG（本周第 1 件事）。

运行：.venv\\Scripts\\python.exe -m paperlab.tests.smoke_pipeline
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from paperlab.io.readers import read_table
from paperlab.plot.export import export_graph
from paperlab.plot.model import Page, LayerSpec, PlotSpec, AxisSpec


def main() -> None:
    rng = np.random.default_rng(0)
    n = 500
    df = pd.DataFrame({
        "time": np.arange(n),
        "signal": np.cumsum(rng.normal(0, 1, n)),
    })

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        csv_path = tmp / "demo.csv"
        png_path = tmp / "demo_300dpi.png"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")

        t0 = time.perf_counter()
        ds = read_table(csv_path)
        ds.meta("time").long_name = "时间"
        ds.meta("time").units = "s"
        ds.meta("signal").long_name = "信号强度"

        page = Page(
            name="smoke",
            layers=[LayerSpec(
                x_axis=AxisSpec(label="时间", unit="s"),
                y_axis=AxisSpec(label="信号强度"),
                plots=[PlotSpec(chart="line_symbol", x="time", y="signal")],
            )],
        )
        out = export_graph(ds, page, png_path, dpi=300)
        elapsed = time.perf_counter() - t0
        print(f"OK  {out}  ({out.stat().st_size / 1024:.1f} KB, 300 dpi, {elapsed:.2f}s)")


if __name__ == "__main__":
    main()
