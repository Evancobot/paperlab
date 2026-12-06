"""P0 过程：线性回归（OLS），输出模型摘要、ANOVA、系数表。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMN, PARAM_COLUMNS, procedure


@procedure(
    key="linear_regression",
    name="线性回归",
    params=[
        ParamSpec("dependent", "因变量", PARAM_COLUMN),
        ParamSpec("independents", "自变量", PARAM_COLUMNS),
    ],
)
def linear_regression(dataset, arguments: dict) -> PivotTable:
    dep = arguments["dependent"]
    indeps = arguments["independents"]
    frame = dataset.analysis_frame()[[dep] + indeps].dropna()
    y = pd.to_numeric(frame[dep], errors="coerce")
    x = frame[indeps].apply(lambda s: pd.to_numeric(s, errors="coerce"))
    x = sm.add_constant(x)

    model = sm.OLS(y, x).fit()
    table = PivotTable(title=f"线性回归 — {dep}")

    # 模型摘要
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["R", "R²", "调整 R²", "估计标准误", "N"]])
    table.add_row([PivotCell(text=v) for v in [
        f"{np.sqrt(model.rsquared):.4f}", f"{model.rsquared:.4f}",
        f"{model.rsquared_adj:.4f}",
        f"{np.sqrt(model.mse_resid):.4f}", str(int(model.nobs)),
    ]])
    table.add_row([PivotCell(text="") for _ in range(5)])

    # ANOVA
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["ANOVA", "平方和", "df", "均方", "F", "p"]])
    table.add_row([PivotCell(text=v) for v in [
        "回归", f"{model.ess:.4f}", str(int(model.df_model)),
        f"{model.mse_model:.4f}", f"{model.fvalue:.4f}", f"{model.f_pvalue:.4f}",
    ]])
    table.add_row([PivotCell(text=v) for v in [
        "残差", f"{model.ssr:.4f}", str(int(model.df_resid)),
        f"{model.mse_resid:.4f}", "", "",
    ]])
    table.add_row([PivotCell(text="") for _ in range(6)])

    # 系数表
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["预测变量", "B", "标准误", "Beta", "t", "p", "VIF"]])
    sx = x.std(ddof=1)
    sy = y.std(ddof=1)
    vif = _vif(x)
    for name in x.columns:
        beta = (model.params[name] * sx[name] / sy) if name != "const" and sy else np.nan
        table.add_row([PivotCell(text=v) for v in [
            "常量" if name == "const" else name,
            f"{model.params[name]:.4f}",
            f"{model.bse[name]:.4f}",
            "—" if name == "const" else f"{beta:.4f}",
            f"{model.tvalues[name]:.4f}",
            f"{model.pvalues[name]:.4f}",
            "—" if name == "const" else f"{vif[name]:.4f}",
        ]])
    return table


def _vif(x: pd.DataFrame) -> dict:
    """方差膨胀因子。"""
    out = {}
    cols = [c for c in x.columns if c != "const"]
    for col in cols:
        others = [c for c in cols if c != col]
        if not others:
            out[col] = 1.0
            continue
        r2 = sm.OLS(x[col], sm.add_constant(x[others])).fit().rsquared
        out[col] = 1.0 / (1.0 - r2) if r2 < 1.0 else float("inf")
    return out
