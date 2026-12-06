"""P0 过程：描述统计（N、均值、标准差、最小/最大、偏度、峰度、缺失数）。"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMNS, procedure


@procedure(
    key="descriptives",
    name="描述统计",
    params=[
        ParamSpec("variables", "变量", PARAM_COLUMNS,
                  help_text="选择一个或多个尺度变量"),
    ],
)
def descriptives(dataset, arguments: dict) -> PivotTable:
    variables = arguments["variables"]
    frame = dataset.analysis_frame()

    table = PivotTable(title="描述统计")
    headers = ["变量", "N", "缺失", "均值", "标准差", "最小值", "最大值", "偏度", "峰度"]
    table.add_row([PivotCell(text=h, is_header=True) for h in headers])

    for name in variables:
        series = pd.to_numeric(frame[name], errors="coerce").dropna()
        n = len(series)
        if n == 0:
            vals = [name, "0", str(dataset.n_rows), "—", "—", "—", "—", "—", "—"]
        else:
            vals = [
                dataset.meta(name).long_name or name,
                str(n),
                str(dataset.n_rows - n),
                f"{series.mean():.4f}",
                f"{series.std(ddof=1):.4f}" if n > 1 else "—",
                _fmt(series.min()),
                _fmt(series.max()),
                f"{series.skew():.4f}" if n >= 3 else "—",
                f"{series.kurt():.4f}" if n >= 4 else "—",
            ]
        table.add_row([PivotCell(text=v) for v in vals])
    return table


def _fmt(value) -> str:
    if isinstance(value, (float, np.floating)):
        return f"{value:.4g}"
    return str(value)
