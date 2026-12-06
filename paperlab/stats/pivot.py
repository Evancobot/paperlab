"""输出表模型：行列层级、单元格合并、脚注、显著性上标，可导出 Word 三线表。

不依赖 Qt，纯数据结构；ui/pivotview 与 report/docx_out 共用。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PivotCell:
    text: str = ""
    colspan: int = 1
    rowspan: int = 1
    is_header: bool = False
    footnote_marks: list[str] = field(default_factory=list)  # 显著性上标


@dataclass
class PivotTable:
    title: str = ""
    # rows[row][col]；合并单元格在被并入位置留 None
    rows: list[list[PivotCell | None]] = field(default_factory=list)
    footnotes: list[str] = field(default_factory=list)
    n_header_rows: int = 1

    def add_row(self, cells: list[PivotCell | None]) -> None:
        self.rows.append(cells)

    def add_footnote(self, text: str) -> str:
        mark = str(len(self.footnotes) + 1)
        self.footnotes.append(f"{mark}. {text}")
        return mark

    @property
    def n_cols(self) -> int:
        return max((len(r) for r in self.rows), default=0)

    def to_matrix(self) -> list[list[str]]:
        """展开合并，返回纯文本矩阵，便于测试与 CSV 导出。"""
        matrix = []
        for row in self.rows:
            matrix.append([c.text if c else "" for c in row])
        return matrix
