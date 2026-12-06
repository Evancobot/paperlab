"""P0 过程：相关分析（Pearson / Spearman / Kendall），矩阵形式输出。"""

from __future__ import annotations

import numpy as np

from scipy import stats

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMNS, PARAM_CHOICE, procedure


@procedure(
    key="correlation",
    name="相关分析",
    params=[
        ParamSpec("variables", "变量", PARAM_COLUMNS),
        ParamSpec("method", "方法", PARAM_CHOICE,
                  default="Pearson", choices=["Pearson", "Spearman", "Kendall"]),
    ],
)
def correlation(dataset, arguments: dict) -> PivotTable:
    variables = arguments["variables"]
    method = arguments.get("method", "Pearson")
    frame = dataset.analysis_frame()[variables].apply(
        lambda s: __import__("pandas").to_numeric(s, errors="coerce")).dropna()

    table = PivotTable(title=f"{method} 相关矩阵")
    table.add_row([PivotCell(text="变量", is_header=True)]
                  + [PivotCell(text=v, is_header=True) for v in variables])

    for row_var in variables:
        cells = [PivotCell(text=row_var)]
        for col_var in variables:
            if row_var == col_var:
                cells.append(PivotCell(text="1"))
                continue
            r, p = _pair(frame[row_var].to_numpy(), frame[col_var].to_numpy(), method)
            mark = _significance_mark(p)
            cells.append(PivotCell(text=f"{r:.4f}{mark}"))
        table.add_row(cells)
    table.add_footnote("** p<0.01，* p<0.05（双侧）。")
    return table


def _pair(x: np.ndarray, y: np.ndarray, method: str) -> tuple[float, float]:
    if method == "Spearman":
        return stats.spearmanr(x, y)
    if method == "Kendall":
        return stats.kendalltau(x, y)
    return stats.pearsonr(x, y)


def _significance_mark(p: float) -> str:
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return ""
