"""P0 过程：单样本 t、独立样本 t（含 Levene）、配对 t。

独立样本 t 的 t/df/p/均值差/95%CI/Levene 需与 SPSS 输出一致到 1e-4（M2 验收）。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMN, PARAM_CHOICE, PARAM_NUMBER, procedure


def _group_split(dataset, test_col: str, group_col: str, g1, g2):
    frame = dataset.analysis_frame()
    series = pd.to_numeric(frame[test_col], errors="coerce")
    groups = frame[group_col]
    a = series[groups == g1].dropna().to_numpy()
    b = series[groups == g2].dropna().to_numpy()
    return a, b


def _levene(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Levene 检验，center='median' 与 SPSS 默认一致。"""
    stat, p = stats.levene(a, b, center="median")
    return float(stat), float(p)


@procedure(
    key="ttest_independent",
    name="独立样本 T 检验",
    params=[
        ParamSpec("test_variable", "检验变量", PARAM_COLUMN),
        ParamSpec("group_variable", "分组变量", PARAM_COLUMN),
        ParamSpec("group_1", "组 1 值", PARAM_NUMBER),
        ParamSpec("group_2", "组 2 值", PARAM_NUMBER),
    ],
)
def ttest_independent(dataset, arguments: dict) -> PivotTable:
    a, b = _group_split(
        dataset,
        arguments["test_variable"],
        arguments["group_variable"],
        arguments["group_1"],
        arguments["group_2"],
    )
    lev_stat, lev_p = _levene(a, b)
    equal_var = lev_p >= 0.05  # SPSS 读法：方差齐看上行
    t_stat, p_value = stats.ttest_ind(a, b, equal_var=equal_var)

    n1, n2 = len(a), len(b)
    m1, m2 = a.mean(), b.mean()
    s1, s2 = a.std(ddof=1), b.std(ddof=1)
    diff = m1 - m2
    if equal_var:
        sp2 = ((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / (n1 + n2 - 2)
        se = np.sqrt(sp2 * (1 / n1 + 1 / n2))
        df = n1 + n2 - 2
    else:
        se = np.sqrt(s1**2 / n1 + s2**2 / n2)
        # Welch-Satterthwaite 自由度
        df = (s1**2 / n1 + s2**2 / n2) ** 2 / (
            (s1**2 / n1) ** 2 / (n1 - 1) + (s2**2 / n2) ** 2 / (n2 - 1)
        )
    ci = stats.t.interval(0.95, df, loc=diff, scale=se)

    table = PivotTable(title="独立样本检验")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["", "Levene F", "Levene p", "t", "df", "p (双侧)",
                    "均值差", "SE 差", "CI 下限", "CI 上限"]])
    row_name = "假设方差相等" if equal_var else "不假设方差相等(Welch)"
    table.add_row([PivotCell(text=v) for v in [
        row_name, f"{lev_stat:.4f}", f"{lev_p:.4f}",
        f"{t_stat:.4f}", f"{df:.4f}", f"{p_value:.4f}",
        f"{diff:.4f}", f"{se:.4f}", f"{ci[0]:.4f}", f"{ci[1]:.4f}",
    ]])
    table.add_footnote("Levene p≥0.05 采用等方差上行结果，否则采用 Welch 下行结果。")
    return table


@procedure(
    key="ttest_one_sample",
    name="单样本 T 检验",
    params=[
        ParamSpec("variable", "检验变量", PARAM_COLUMN),
        ParamSpec("test_value", "检验值", PARAM_NUMBER, default=0),
    ],
)
def ttest_one_sample(dataset, arguments: dict) -> PivotTable:
    frame = dataset.analysis_frame()
    values = pd.to_numeric(frame[arguments["variable"]], errors="coerce").dropna().to_numpy()
    test_value = float(arguments.get("test_value", 0))
    t_stat, p_value = stats.ttest_1samp(values, test_value)
    n = len(values)
    mean = values.mean()
    se = values.std(ddof=1) / np.sqrt(n)
    ci = stats.t.interval(0.95, n - 1, loc=mean, scale=se)

    table = PivotTable(title="单样本检验")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["变量", "N", "均值", "检验值", "t", "df", "p (双侧)", "CI 下限", "CI 上限"]])
    table.add_row([PivotCell(text=v) for v in [
        arguments["variable"], str(n), f"{mean:.4f}", f"{test_value:.4f}",
        f"{t_stat:.4f}", str(n - 1), f"{p_value:.4f}",
        f"{ci[0]:.4f}", f"{ci[1]:.4f}",
    ]])
    return table


@procedure(
    key="ttest_paired",
    name="配对样本 T 检验",
    params=[
        ParamSpec("variable_1", "变量 1", PARAM_COLUMN),
        ParamSpec("variable_2", "变量 2", PARAM_COLUMN),
    ],
)
def ttest_paired(dataset, arguments: dict) -> PivotTable:
    frame = dataset.analysis_frame()
    pair = frame[[arguments["variable_1"], arguments["variable_2"]]].dropna()
    a = pd.to_numeric(pair.iloc[:, 0], errors="coerce").to_numpy()
    b = pd.to_numeric(pair.iloc[:, 1], errors="coerce").to_numpy()
    t_stat, p_value = stats.ttest_rel(a, b)
    diff = a - b
    n = len(diff)
    se = diff.std(ddof=1) / np.sqrt(n)
    ci = stats.t.interval(0.95, n - 1, loc=diff.mean(), scale=se)

    table = PivotTable(title="配对样本检验")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["配对", "N", "均值差", "SD 差", "t", "df", "p (双侧)", "CI 下限", "CI 上限"]])
    table.add_row([PivotCell(text=v) for v in [
        f"{arguments['variable_1']} - {arguments['variable_2']}", str(n),
        f"{diff.mean():.4f}", f"{diff.std(ddof=1):.4f}",
        f"{t_stat:.4f}", str(n - 1), f"{p_value:.4f}",
        f"{ci[0]:.4f}", f"{ci[1]:.4f}",
    ]])
    return table
