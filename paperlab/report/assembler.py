"""报告编排：把统计产物（表+方法/结果段落）与图按顺序组织成可导出的草稿。

顺序管理器 UI 操作的是"逻辑条目"（一次分析 = 方法段+结果段+一张表，整体移动），
导出 docx 时再展开成 builder.Report 的原子块。PDF 由 Word COM 桥转换，
Word 不可用时抛 WordNotAvailableError，由上层决定是否只保留 docx。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..bridge.word_com import WordBridge, WordNotAvailableError
from ..stats.narrative import Narrative, build_narrative
from ..stats.pivot import PivotTable
from .builder import Report
from .docx_out import build_docx

# 逻辑条目类型
ITEM_ANALYSIS = "analysis"
ITEM_FIGURE = "figure"
ITEM_HEADING = "heading"
ITEM_PARAGRAPH = "paragraph"


@dataclass
class DraftItem:
    kind: str
    payload: object                       # 含义随 kind，见 ReportDraft.add_*
    title: str = ""                       # 列表里展示用的短标题

    @property
    def display_text(self) -> str:
        if self.kind == ITEM_ANALYSIS:
            return f"[分析] {self.title}"
        if self.kind == ITEM_FIGURE:
            return f"[图] {self.title}"
        if self.kind == ITEM_HEADING:
            return f"[标题] {self.payload}"
        return f"[段落] {str(self.payload)[:30]}"


@dataclass
class AnalysisPayload:
    spec_key: str
    spec_name: str
    table: PivotTable
    narrative: Narrative
    arguments: dict = field(default_factory=dict)


class ReportDraft:
    """可排序的报告草稿：条目级增删移动，导出 docx / PDF。"""

    def __init__(self, title: str = "分析报告"):
        self.title = title
        self.items: list[DraftItem] = []

    # ---- 收集条目 -------------------------------------------------
    def add_analysis(self, spec_key: str, spec_name: str, table: PivotTable,
                     arguments: dict) -> DraftItem:
        narrative = build_narrative(spec_key, table, arguments)
        payload = AnalysisPayload(spec_key, spec_name, table, narrative, arguments)
        item = DraftItem(ITEM_ANALYSIS, payload, title=table.title)
        self.items.append(item)
        return item

    def add_figure(self, image_path: str | Path, caption: str) -> DraftItem:
        item = DraftItem(ITEM_FIGURE, str(image_path), title=caption or Path(image_path).name)
        self.items.append(item)
        return item

    def add_heading(self, text: str) -> DraftItem:
        item = DraftItem(ITEM_HEADING, text)
        self.items.append(item)
        return item

    def add_paragraph(self, text: str) -> DraftItem:
        item = DraftItem(ITEM_PARAGRAPH, text)
        self.items.append(item)
        return item

    # ---- 顺序管理 -------------------------------------------------
    def move_up(self, index: int) -> None:
        if index > 0:
            self.items[index - 1], self.items[index] = self.items[index], self.items[index - 1]

    def move_down(self, index: int) -> None:
        if 0 <= index < len(self.items) - 1:
            self.items[index + 1], self.items[index] = self.items[index], self.items[index + 1]

    def remove(self, index: int) -> DraftItem:
        return self.items.pop(index)

    def clear(self) -> None:
        self.items.clear()

    # ---- 导出 -----------------------------------------------------
    def to_report(self) -> Report:
        report = Report(title=self.title)
        for item in self.items:
            if item.kind == ITEM_HEADING:
                report.heading(str(item.payload))
            elif item.kind == ITEM_PARAGRAPH:
                report.paragraph(str(item.payload))
            elif item.kind == ITEM_ANALYSIS:
                p: AnalysisPayload = item.payload
                report.paragraph(f"方法：{p.narrative.method}")
                report.paragraph(f"结果：{p.narrative.result}")
                report.add_table(p.table)
            elif item.kind == ITEM_FIGURE:
                report.add_image(item.payload, caption=item.title)
        return report

    def export_docx(self, path: str | Path) -> Path:
        return build_docx(self.to_report(), path)

    def export_pdf(self, pdf_path: str | Path) -> tuple[Path, Path]:
        """先出同名 docx 再转 PDF，返回 (docx 路径, pdf 路径)。

        Word 缺失时抛 WordNotAvailableError，调用方可降级为仅交付 docx。
        """
        pdf_path = Path(pdf_path)
        docx_path = pdf_path.with_suffix(".docx")
        self.export_docx(docx_path)
        if not WordBridge.is_available():
            raise WordNotAvailableError("pywin32 未安装，无法调用 Word 转 PDF")
        pdf = WordBridge.instance().docx_to_pdf(docx_path, pdf_path)
        return docx_path, pdf

    # ---- 统计 -----------------------------------------------------
    def count(self, kind: str) -> int:
        return sum(1 for it in self.items if it.kind == kind)
