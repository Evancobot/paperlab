"""绘图主题：字体、配色、线宽、刻度朝向、四边框、图例样式。

内置"中文期刊"预设：宋体 + Times New Roman、刻度内向、300 dpi 友好。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PlotTheme:
    name: str = "中文期刊"
    font_family: str = "Times New Roman"
    cjk_family: str = "SimSun"          # 宋体
    font_size: float = 10.5
    axes_linewidth: float = 1.0
    tick_direction: str = "in"          # 刻度内向，期刊惯例
    frame_all: bool = True              # 四边框
    legend_frame: bool = False
    color_cycle: list[str] = field(default_factory=lambda: [
        "#1f4e79", "#c00000", "#548235", "#7030a0", "#bf8f00",
        "#2e75b6", "#a65628", "#4d4d4d",
    ])
    fig_dpi: int = 300
    single_column_cm: float = 8.0       # 单栏宽
    double_column_cm: float = 16.0      # 双栏宽

    def apply(self) -> None:
        """应用到 matplotlib 全局 rcParams。"""
        import matplotlib as mpl

        mpl.rcParams.update({
            # 字体族列表：英文走 Times New Roman，缺的中文象形字回落到宋体
            "font.family": [self.font_family, self.cjk_family, "DejaVu Serif"],
            "font.size": self.font_size,
            "mathtext.fontset": "stix",
            "axes.unicode_minus": False,
            "axes.linewidth": self.axes_linewidth,
            "axes.prop_cycle": mpl.cycler(color=self.color_cycle),
            "xtick.direction": self.tick_direction,
            "ytick.direction": self.tick_direction,
            "xtick.top": self.frame_all,
            "ytick.right": self.frame_all,
            "axes.spines.top": self.frame_all,
            "axes.spines.right": self.frame_all,
            "legend.frameon": self.legend_frame,
            "figure.dpi": 100,
            "savefig.dpi": self.fig_dpi,
            "savefig.bbox": "tight",
            "pdf.fonttype": 42,         # TrueType 嵌入，避免 Type 3
            "ps.fonttype": 42,
            "font.serif": [self.font_family, self.cjk_family, "DejaVu Serif"],
            "font.sans-serif": [self.cjk_family, self.font_family, "DejaVu Sans"],
        })


THEMES: dict[str, PlotTheme] = {
    "中文期刊": PlotTheme(),
    "默认": PlotTheme(
        name="默认",
        cjk_family="Microsoft YaHei",
        tick_direction="out",
        frame_all=False,
        legend_frame=True,
    ),
}


def get_theme(name: str = "中文期刊") -> PlotTheme:
    return THEMES.get(name, THEMES["中文期刊"])
