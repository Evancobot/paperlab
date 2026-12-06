"""P0 过程：交叉表 + 卡方检验（Pearson、自由度、p）。"""

from __future__ import annotations

import pandas as pd
from scipy.stats import chi2_contingency

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMN, procedure


@procedure(
    key="crosstab",
    name="交叉表与卡方",
    params=[
        ParamSpec("row_variable", "行变量", PARAM_COLUMN),
        ParamSpec("col_variable", "列变量", PARAM_COLUMN),
    ],
)
def crosstab(dataset, arguments: dict) -> PivotTable:
    row_name = arguments["row_variable"]
    col_name = arguments["col_variable"]
    frame = dataset.analysis_frame()
    pivot = pd.crosstab(frame[row_name], frame[col_name])

    table = PivotTable(title=f"交叉表 — {row_name} × {col_name}")
    col_labels = [dataset.meta(col_name).label_for(v) for v in pivot.columns]
    header = [dataset.meta(row_name).long_name or row_name] + col_labels + ["合计"]
    table.add_row([PivotCell(text=h, is_header=True) for h in header])
    for idx, row in pivot.iterrows():
        cells = [dataset.meta(row_name).label_for(idx)]
        cells.extend(str(int(v)) for v in row)
        cells.append(str(int(row.sum())))
        table.add_row([PivotCell(text=c) for c in cells])
    total_row = ["合计"] + [str(int(v)) for v in pivot.sum(axis=0)] + [str(int(pivot.values.sum()))]
    table.add_row([PivotCell(text=c) for c in total_row])

    chi2, p, dof, expected = chi2_contingency(pivot.to_numpy())
    table.add_row([PivotCell(text="") for _ in header])
    table.add_row([PivotCell(text=v) for v in [
        "Pearson 卡方", f"值={chi2:.4f}", f"df={dof}", f"p={p:.4f}",
    ]])
    n_small = int((expected < 5).sum())
    if n_small:
        table.add_footnote(f"有 {n_small} 个单元格期望频数小于 5，卡方结果需谨慎。")
    return table
