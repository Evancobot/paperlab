"""图对象模型：Page -> Layer[] -> Axis/Plot[]，与 Origin 层级同构。

spec 可序列化为 JSON，可 diff、可复用、可存进 .pflab。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from enum import Enum

# P0 八种图型
CHART_SCATTER = "scatter"
CHART_LINE_SYMBOL = "line_symbol"
CHART_LINE = "line"
CHART_BAR = "bar"
CHART_BAR_STACKED = "bar_stacked"
CHART_ERRORBAR = "errorbar"
CHART_BOX = "box"
CHART_HISTOGRAM = "histogram"
CHART_DOUBLE_Y = "double_y"

P0_CHARTS = (
    CHART_SCATTER, CHART_LINE_SYMBOL, CHART_LINE, CHART_BAR,
    CHART_BAR_STACKED, CHART_ERRORBAR, CHART_BOX, CHART_HISTOGRAM, CHART_DOUBLE_Y,
)


class ChartType(str, Enum):
    SCATTER = CHART_SCATTER
    LINE_SYMBOL = CHART_LINE_SYMBOL
    LINE = CHART_LINE
    BAR = CHART_BAR
    BAR_STACKED = CHART_BAR_STACKED
    ERRORBAR = CHART_ERRORBAR
    BOX = CHART_BOX
    HISTOGRAM = CHART_HISTOGRAM
    DOUBLE_Y = CHART_DOUBLE_Y


@dataclass
class AxisSpec:
    label: str = ""
    unit: str = ""
    min: float | None = None
    max: float | None = None
    log_scale: bool = False

    @property
    def title(self) -> str:
        return f"{self.label} ({self.unit})" if self.unit else self.label


@dataclass
class PlotSpec:
    """单图层内的一条绘图元素。"""

    chart: str = CHART_SCATTER
    x: str = ""
    y: str = ""
    y_err: str = ""              # 误差棒列
    group: str = ""              # 分组列（柱状/箱线）
    bins: int = 20               # 直方图
    label: str = ""
    style: dict = field(default_factory=dict)


@dataclass
class LayerSpec:
    plots: list[PlotSpec] = field(default_factory=list)
    x_axis: AxisSpec = field(default_factory=AxisSpec)
    y_axis: AxisSpec = field(default_factory=AxisSpec)
    y2_axis: AxisSpec | None = None
    title: str = ""
    show_legend: bool = True


@dataclass
class Page:
    """一张图页。M0 单图层，M1 多面板时扩展 layers。"""

    name: str = "Graph1"
    dataset_name: str = ""
    width_cm: float = 16.0
    height_cm: float = 10.0
    theme: str = "中文期刊"
    layers: list[LayerSpec] = field(default_factory=lambda: [LayerSpec()])

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=indent)

    @classmethod
    def from_json(cls, text: str) -> "Page":
        raw = json.loads(text)
        page = cls(
            name=raw.get("name", "Graph1"),
            dataset_name=raw.get("dataset_name", ""),
            width_cm=raw.get("width_cm", 16.0),
            height_cm=raw.get("height_cm", 10.0),
            theme=raw.get("theme", "中文期刊"),
        )
        page.layers = [_layer_from_dict(d) for d in raw.get("layers", [])]
        if not page.layers:
            page.layers = [LayerSpec()]
        return page


def _layer_from_dict(d: dict) -> LayerSpec:
    layer = LayerSpec(
        title=d.get("title", ""),
        show_legend=d.get("show_legend", True),
        x_axis=_axis_from_dict(d.get("x_axis", {})),
        y_axis=_axis_from_dict(d.get("y_axis", {})),
    )
    if d.get("y2_axis"):
        layer.y2_axis = _axis_from_dict(d["y2_axis"])
    layer.plots = [PlotSpec(**p) for p in d.get("plots", [])]
    return layer


def _axis_from_dict(d: dict) -> AxisSpec:
    return AxisSpec(
        label=d.get("label", ""),
        unit=d.get("unit", ""),
        min=d.get("min"),
        max=d.get("max"),
        log_scale=d.get("log_scale", False),
    )
