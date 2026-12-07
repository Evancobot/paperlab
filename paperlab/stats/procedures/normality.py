"""P1 过程：正态性检验（Shapiro-Wilk 与单样本 Kolmogorov-Smirnov）。

逐变量给出统计量、自由度 N 与 p 值；p<0.05 拒绝"服从正态分布"的原假设。
Shapiro-Wilk 适用 3≤N≤5000，超出范围该列以"—"标注，不影响其它变量出结果。
K-S 以样本均值、样本标准差（ddof=1）估计正态参数，与 SPSS"正态"分布设定口径一致。
"""

from __future__ import annotations

import pandas as pd
from scipy import stats

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMNS, procedure

_DASH = "—"


def _series(dataset, col: str):
    frame = dataset.analysis_frame()
    return pd.to_numeric(frame[col], errors="coerce").dropna().to_numpy()


@procedure(
    key="normality",
    name="正态性检验",
    params=[
        ParamSpec("variables", "检验变量", PARAM_COLUMNS,
                  help_text="可多选，逐变量检验"),
    ],
)
def normality(dataset, arguments: dict) -> PivotTable:
    variables = arguments["variables"]

    table = PivotTable(title="正态性检验")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["变量", "N",
                    "Shapiro-Wilk 统计量", "Shapiro-Wilk df", "Shapiro-Wilk p",
                    "K-S 统计量", "K-S df", "K-S p"]])

    for col in variables:
        values = _series(dataset, col)
        n = len(values)

        # Shapiro-Wilk：scipy 仅支持 3~5000 个样本
        if 3 <= n <= 5000:
            sw_stat, sw_p = stats.shapiro(values)
            sw_cells = [f"{sw_stat:.4f}", str(n), f"{sw_p:.4f}"]
        else:
            sw_cells = [_DASH, _DASH, _DASH]

        # 单样本 K-S：以样本均值/样本标准差作为正态分布参数
        mu, sigma = values.mean(), values.std(ddof=1)
        ks_stat, ks_p = stats.kstest(
            values, lambda x: stats.norm.cdf(x, mu, sigma))
        ks_cells = [f"{ks_stat:.4f}", str(n), f"{ks_p:.4f}"]

        table.add_row([PivotCell(text=v) for v in
                       [col, str(n), *sw_cells, *ks_cells]])

    table.add_footnote("原假设 H0：变量服从正态分布；p<0.05 拒绝 H0，即不满足正态性。")
    table.add_footnote("Shapiro-Wilk 适用于 3≤N≤5000，样本量超出时以“—”标注。")
    return table
