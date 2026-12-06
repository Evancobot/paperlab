"""报告拼装：按统计过程执行顺序收集输出表与图，形成报告结构。"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..stats.pivot import PivotTable


@dataclass
class ReportBlock:
    kind: str                  # "heading" | "table" | "image" | "paragraph"
    content: object = None
    caption: str = ""


@dataclass
class Report:
    title: str = "分析报告"
    blocks: list[ReportBlock] = field(default_factory=list)

    def heading(self, text: str) -> None:
        self.blocks.append(ReportBlock("heading", text))

    def add_table(self, table: PivotTable) -> None:
        self.blocks.append(ReportBlock("table", table, caption=table.title))

    def add_image(self, image_path: str, caption: str = "") -> None:
        self.blocks.append(ReportBlock("image", image_path, caption=caption))

    def paragraph(self, text: str) -> None:
        self.blocks.append(ReportBlock("paragraph", text))
