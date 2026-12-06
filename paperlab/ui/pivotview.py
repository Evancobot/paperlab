"""PivotTable 的 Qt 渲染：标题 + 输出表 + 脚注，对齐 SPSS 输出查看器。

支持：
- 表头行加粗、底色；
- colspan/rowspan 合并单元格（QTableWidget.setSpan）；
- 显著性上标（单元格文本内嵌的 **/*，以及 PivotCell.footnote_marks）走富文本委托；
- 表底脚注逐条列出；
- 单元格复制为 TSV，可直接粘贴进 Word/Excel。
"""

from __future__ import annotations

import html
import re

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QTextDocument
from PySide6.QtWidgets import (
    QApplication, QLabel, QStyledItemDelegate, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..stats.pivot import PivotCell, PivotTable

HEADER_BG = QColor(232, 237, 244)
TITLE_FONT_PT = 12
_STAR_MARKS = re.compile(r"\*+")


def _rich_text(cell: PivotCell | None) -> str:
    """把单元格文本转成富文本：显著性 **/* 与脚注序号以上标显示。"""
    if cell is None:
        return ""
    text = html.escape(cell.text)
    # 内嵌显著性标记（相关矩阵的 r=0.19*、0.19**），整段星号一次包进 sup
    text = _STAR_MARKS.sub(lambda m: f"<sup>{m.group(0)}</sup>", text)
    if cell.footnote_marks:
        marks = "".join(html.escape(str(m)) for m in cell.footnote_marks)
        text = f"{text}<sup>{marks}</sup>"
    return text


class PivotCellDelegate(QStyledItemDelegate):
    """用 QTextDocument 画富文本，支持上标；表头加粗居中。"""

    def paint(self, painter, option, index) -> None:
        self.initStyleOption(option, index)
        painter.save()
        doc = QTextDocument()
        doc.setHtml(index.data(Qt.DisplayRole) or "")
        doc.setDefaultFont(option.font)
        rect = option.rect.adjusted(5, 2, -5, -2)
        painter.translate(rect.topLeft())
        # 文本垂直居中：按文档高度补偿
        doc.setTextWidth(rect.width())
        y_offset = max((rect.height() - int(doc.size().height())) / 2, 0)
        painter.translate(0, y_offset)
        doc.drawContents(painter)
        painter.restore()

    def sizeHint(self, option, index) -> QSize:
        doc = QTextDocument()
        doc.setHtml(index.data(Qt.DisplayRole) or "")
        doc.setDefaultFont(option.font)
        doc.setTextWidth(option.rect.width() if option.rect.width() > 0 else 300)
        size = doc.size().toSize()
        return QSize(max(size.width(), 40), size.height() + 8)


class PivotView(QWidget):
    """一张 PivotTable 的完整输出视图（标题 / 表 / 脚注）。"""

    def __init__(self, table: PivotTable | None = None, parent=None):
        super().__init__(parent)
        self._table: PivotTable | None = None

        self._title = QLabel()
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(TITLE_FONT_PT)
        self._title.setFont(title_font)

        self._grid = QTableWidget(self)
        self._grid.setItemDelegate(PivotCellDelegate(self._grid))
        self._grid.verticalHeader().setVisible(False)
        self._grid.horizontalHeader().setVisible(False)
        self._grid.setEditTriggers(QTableWidget.NoEditTriggers)
        self._grid.setSelectionMode(QTableWidget.ContiguousSelection)
        self._grid.setShowGrid(True)

        self._footnotes = QLabel()
        self._footnotes.setWordWrap(True)
        foot_font = self._footnotes.font()
        foot_font.setPointSizeF(max(foot_font.pointSizeF() - 1, 7.5))
        self._footnotes.setFont(foot_font)
        self._footnotes.setStyleSheet("color: #555;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        layout.addWidget(self._title)
        layout.addWidget(self._grid)
        layout.addWidget(self._footnotes)

        if table is not None:
            self.set_pivot_table(table)

    def set_pivot_table(self, table: PivotTable) -> None:
        self._table = table
        self._title.setText(table.title)
        n_rows, n_cols = len(table.rows), table.n_cols
        self._grid.clear()
        self._grid.setRowCount(n_rows)
        self._grid.setColumnCount(n_cols)
        self._grid.clearSpans()

        for r, row in enumerate(table.rows):
            for c, cell in enumerate(row):
                item = QTableWidgetItem(_rich_text(cell))
                if cell is not None and cell.is_header:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                    item.setBackground(HEADER_BG)
                    item.setTextAlignment(Qt.AlignCenter)
                else:
                    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignRight
                                          if _looks_numeric(cell) else Qt.AlignVCenter | Qt.AlignLeft)
                self._grid.setItem(r, c, item)
                if cell is not None and (cell.colspan > 1 or cell.rowspan > 1):
                    self._grid.setSpan(r, c, cell.rowspan, cell.colspan)

        self._grid.resizeColumnsToContents()
        self._grid.resizeRowsToContents()
        self._footnotes.setText("\n".join(table.footnotes))
        self._footnotes.setVisible(bool(table.footnotes))

    @property
    def pivot_table(self) -> PivotTable | None:
        return self._table

    def copy_selected(self) -> None:
        """选中区域复制为 TSV。"""
        ranges = self._grid.selectedRanges()
        if not ranges:
            return
        rng = ranges[0]
        lines = []
        for r in range(rng.topRow(), rng.bottomRow() + 1):
            values = []
            for c in range(rng.leftColumn(), rng.rightColumn() + 1):
                row = self._table.rows[r] if self._table and r < len(self._table.rows) else []
                cell = row[c] if c < len(row) else None
                values.append(cell.text if cell else "")
            lines.append("\t".join(values))
        QApplication.clipboard().setText("\n".join(lines))


def _looks_numeric(cell: PivotCell | None) -> bool:
    if cell is None or not cell.text:
        return False
    text = cell.text.rstrip("*").rstrip("%").replace(",", "")
    try:
        float(text)
        return True
    except ValueError:
        return False
