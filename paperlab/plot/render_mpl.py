"""PlotSpec -> matplotlib Figure 的内置渲染器（默认引擎，永远可用）。"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # 无显示环境也能渲染；UI 内嵌时由 FigureCanvas 接管
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from . import model
from .themes import get_theme

MAX_SCATTER_POINTS = 50_000
CM_PER_INCH = 2.54


def render_page(dataset: Dataset, page: model.Page):
    """按 Page 规格渲染，返回 matplotlib Figure。"""
    theme = get_theme(page.theme)
    theme.apply()
    fig, ax = plt.subplots(
        figsize=(page.width_cm / CM_PER_INCH, page.height_cm / CM_PER_INCH),
    )
    layer = page.layers[0]
    frame = dataset.analysis_frame()

    ax2 = None
    for spec in layer.plots:
        ax2 = _draw_plot(ax, ax2, frame, spec, page)

    _apply_axis(ax, layer.x_axis, layer.y_axis)
    if ax2 is not None and layer.y2_axis is not None:
        _apply_axis(ax2, layer.x_axis, layer.y2_axis, twin=True)
    if layer.title:
        ax.set_title(layer.title)
    if layer.show_legend:
        handles, labels = ax.get_legend_handles_labels()
        if ax2 is not None:
            h2, l2 = ax2.get_legend_handles_labels()
            handles, labels = handles + h2, labels + l2
        if handles:
            ax.legend(handles, labels, loc="best")
    fig.tight_layout()
    return fig


def _draw_plot(ax, ax2, df: pd.DataFrame, spec: model.PlotSpec, page: model.Page):
    chart = spec.chart
    if chart == model.CHART_SCATTER:
        x, y = _columns(df, spec.x, spec.y)
        x, y = _downsample(x, y)
        ax.scatter(x, y, s=18, label=spec.label or None, **_scatter_kw(spec))
    elif chart == model.CHART_LINE:
        x, y = _columns(df, spec.x, spec.y)
        ax.plot(x, y, linestyle="-", marker="none", label=spec.label or None)
    elif chart == model.CHART_LINE_SYMBOL:
        x, y = _columns(df, spec.x, spec.y)
        ax.plot(x, y, linestyle="-", marker="o", markersize=4, label=spec.label or None)
    elif chart == model.CHART_BAR:
        _draw_bars(ax, df, spec, stacked=False)
    elif chart == model.CHART_BAR_STACKED:
        _draw_bars(ax, df, spec, stacked=True)
    elif chart == model.CHART_ERRORBAR:
        x, y = _columns(df, spec.x, spec.y)
        err = df[spec.y_err].to_numpy() if spec.y_err else None
        ax.errorbar(x, y, yerr=err, fmt="o", capsize=3, label=spec.label or None)
    elif chart == model.CHART_BOX:
        _draw_box(ax, df, spec)
    elif chart == model.CHART_HISTOGRAM:
        y = df[spec.y].dropna().to_numpy()
        ax.hist(y, bins=spec.bins, edgecolor="white", label=spec.label or None)
    elif chart == model.CHART_DOUBLE_Y:
        x, y = _columns(df, spec.x, spec.y)
        if ax2 is None:
            ax2 = ax.twinx()
        ax2.plot(x, y, color="#c00000", marker="s", markersize=4,
                 label=spec.label or spec.y)
    else:
        raise ValueError(f"未知图型: {chart}")
    return ax2


def _draw_bars(ax, df: pd.DataFrame, spec: model.PlotSpec, stacked: bool) -> None:
    x_col, y_col = spec.x, spec.y
    if spec.group and spec.group != x_col:
        pivot = df.pivot_table(index=x_col, columns=spec.group, values=y_col, aggfunc="mean")
        pivot.plot(kind="bar", ax=ax, stacked=stacked, width=0.8, edgecolor="white")
    else:
        # x 与分组同列（或无分组）：普通分组均值柱
        grouped = df.groupby(x_col, observed=True)[y_col].mean()
        ax.bar(grouped.index.astype(str), grouped.to_numpy(), width=0.8,
               label=spec.label or None)
    ax.tick_params(axis="x", rotation=0)


def _draw_box(ax, df: pd.DataFrame, spec: model.PlotSpec) -> None:
    if spec.group:
        groups = [g[spec.y].dropna().to_numpy()
                  for _, g in df.groupby(spec.group, observed=True)]
        labels = [str(k) for k in df.groupby(spec.group, observed=True).groups.keys()]
        bp = ax.boxplot(groups, tick_labels=labels, patch_artist=True, showmeans=True)
        for patch in bp["boxes"]:
            patch.set_facecolor("#9dc3e6")
            patch.set_edgecolor("#1f4e79")
    else:
        bp = ax.boxplot(df[spec.y].dropna().to_numpy(), patch_artist=True, showmeans=True)
        bp["boxes"][0].set_facecolor("#9dc3e6")
        bp["boxes"][0].set_edgecolor("#1f4e79")


def _apply_axis(ax, x_spec: model.AxisSpec, y_spec: model.AxisSpec, twin: bool = False) -> None:
    ax.set_xlabel(x_spec.title)
    ax.set_ylabel(y_spec.title)
    if x_spec.min is not None or x_spec.max is not None:
        ax.set_xlim(x_spec.min, x_spec.max)
    if y_spec.min is not None or y_spec.max is not None:
        ax.set_ylim(y_spec.min, y_spec.max)
    if x_spec.log_scale:
        ax.set_xscale("log")
    if y_spec.log_scale:
        ax.set_yscale("log")


def _columns(df: pd.DataFrame, *names: str):
    return tuple(df[n].to_numpy() for n in names)


def _downsample(x: np.ndarray, y: np.ndarray):
    """超 5 万点等距抽稀，防止 matplotlib 交互卡顿。"""
    n = len(x)
    if n <= MAX_SCATTER_POINTS:
        return x, y
    idx = np.linspace(0, n - 1, MAX_SCATTER_POINTS).astype(int)
    return x[idx], y[idx]


def _scatter_kw(spec: model.PlotSpec) -> dict:
    allowed = ("color", "s", "alpha", "marker")
    return {k: v for k, v in spec.style.items() if k in allowed}
