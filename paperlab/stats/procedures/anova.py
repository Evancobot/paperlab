"""P0 过程：单因素 ANOVA + 事后比较（LSD / Tukey HSD）。

事后检验需与 SPSS 一致到 1e-4（M2 验收）。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multicomp import pairwise_tukeyhsd

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMN, PARAM_CHOICE, procedure


@procedure(
    key="one_way_anova",
    name="单因素方差分析",
    params=[
        ParamSpec("dependent", "因变量", PARAM_COLUMN),
        ParamSpec("factor", "因子", PARAM_COLUMN),
        ParamSpec("post_hoc", "事后检验", PARAM_CHOICE,
                  default="LSD", choices=["LSD", "Tukey"]),
    ],
)
def one_way_anova(dataset, arguments: dict) -> PivotTable:
    dep = arguments["dependent"]
    factor = arguments["factor"]
    frame = dataset.analysis_frame()
    frame = frame[[dep, factor]].dropna()
    groups = [g[dep].to_numpy() for _, g in frame.groupby(factor, observed=True)]
    labels = [str(k) for k in frame.groupby(factor, observed=True).groups.keys()]

    f_stat, p_value = stats.f_oneway(*groups)

    table = PivotTable(title="单因素方差分析")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["", "平方和", "df", "均方", "F", "p"]])
    grand_mean = frame[dep].mean()
    ss_between = sum(len(g) * (g.mean() - grand_mean) ** 2 for g in groups)
    ss_within = sum(((g - g.mean()) ** 2).sum() for g in groups)
    k, n = len(groups), len(frame)
    table.add_row([PivotCell(text=v) for v in [
        "组间", f"{ss_between:.4f}", str(k - 1), f"{ss_between / (k - 1):.4f}",
        f"{f_stat:.4f}", f"{p_value:.4f}",
    ]])
    table.add_row([PivotCell(text=v) for v in [
        "组内", f"{ss_within:.4f}", str(n - k), f"{ss_within / (n - k):.4f}", "", "",
    ]])

    table.add_row([PivotCell(text="") for _ in range(6)])
    if arguments.get("post_hoc", "LSD") == "Tukey":
        _tukey_rows(table, frame, dep, factor)
    else:
        _lsd_rows(table, groups, labels, ss_within, n, k)
    return table


def _lsd_rows(table: PivotTable, groups, labels, ss_within, n, k) -> None:
    """LSD：等价于未校正的两两 t 检验，共用组内均方 MSE。"""
    mse = ss_within / (n - k)
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["LSD 比较", "均值差(I-J)", "SE", "p", "CI 下限", "CI 上限"]])
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            ni, nj = len(groups[i]), len(groups[j])
            diff = groups[i].mean() - groups[j].mean()
            se = np.sqrt(mse * (1 / ni + 1 / nj))
            t_stat = diff / se
            p = 2 * stats.t.sf(abs(t_stat), n - k)
            tcrit = stats.t.ppf(0.975, n - k)
            table.add_row([PivotCell(text=v) for v in [
                f"{labels[i]} - {labels[j]}", f"{diff:.4f}", f"{se:.4f}", f"{p:.4f}",
                f"{diff - tcrit * se:.4f}", f"{diff + tcrit * se:.4f}",
            ]])


def _tukey_rows(table: PivotTable, frame, dep, factor) -> None:
    result = pairwise_tukeyhsd(frame[dep], frame[factor].astype(str))
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["Tukey 比较", "均值差", "p-adj", "CI 下限", "CI 上限", "显著"]])
    for row in result.summary().data[1:]:
        g1, g2, diff, p_adj, ci_lo, ci_hi, reject = row
        table.add_row([PivotCell(text=v) for v in [
            f"{g1} - {g2}", f"{float(diff):.4f}", f"{float(p_adj):.4f}",
            f"{float(ci_lo):.4f}", f"{float(ci_hi):.4f}", "是" if reject else "否",
        ]])
