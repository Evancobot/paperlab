"""工作表：QAbstractTableModel 虚拟化 + 双行列头（短名 / 单位），对齐 Origin。

Qt 只请求可视区单元格的数据，10 万行不会整体预载。
"""

from __future__ import annotations

import math

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, Qt, QModelIndex
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QHeaderView, QTableView

from ..core.dataset import Dataset, DTYPE_STR, DTYPE_DATETIME

MASKED_BG = QColor(245, 245, 245)
MASKED_FG = QColor(160, 160, 160)


class TwoLineHeader(QHeaderView):
    """列头两行：第一行短名（加粗），第二行单位/长名（灰色小字）。"""

    def __init__(self, metas_provider, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self._metas = metas_provider
        self.setFixedHeight(38)
        self.setSectionsMovable(False)

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        painter.save()
        super().paintSection(painter, rect, logical_index)  # 背景与边框交给基类
        painter.restore()

        metas = self._metas()
        if logical_index >= len(metas):
            return
        meta = metas[logical_index]
        painter.save()
        painter.setClipRect(rect)
        # 第一行：短名
        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(30, 30, 30))
        painter.drawText(rect.adjusted(6, 2, -6, 0),
                         Qt.AlignLeft | Qt.AlignTop, meta.name)
        # 第二行：单位优先，其次长名
        sub = meta.units or meta.long_name
        if sub:
            font.setBold(False)
            font.setPointSizeF(max(font.pointSizeF() - 1.5, 7.0))
            painter.setFont(font)
            painter.setPen(QColor(110, 110, 110))
            painter.drawText(rect.adjusted(6, 0, -6, -3),
                             Qt.AlignLeft | Qt.AlignBottom, sub)
        painter.restore()


class WorksheetModel(QAbstractTableModel):
    def __init__(self, dataset: Dataset, parent=None):
        super().__init__(parent)
        self._ds = dataset

    @property
    def dataset(self) -> Dataset:
        return self._ds

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self._ds.n_rows

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self._ds.n_cols

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        meta = self._ds.metas[index.column()]
        value = self._ds.df.iat[index.row(), index.column()]

        if role in (Qt.DisplayRole, Qt.EditRole):
            return _format_cell(value, role == Qt.EditRole)
        if role == Qt.BackgroundRole and meta.mask:
            return MASKED_BG
        if role == Qt.ForegroundRole and meta.mask:
            return MASKED_FG
        if role == Qt.TextAlignmentRole:
            return Qt.AlignRight if meta.dtype not in (DTYPE_STR, DTYPE_DATETIME) else Qt.AlignLeft
        if role == Qt.ToolTipRole and (meta.long_name or meta.comment):
            return meta.comment or meta.long_name
        return None

    def setData(self, index: QModelIndex, value, role: int = Qt.EditRole) -> bool:
        if role != Qt.EditRole or not index.isValid():
            return False
        meta = self._ds.metas[index.column()]
        try:
            converted = _convert(value, meta.dtype)
        except (ValueError, TypeError):
            return False
        self._ds.set_value(index.row(), index.column(), converted)
        self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole])
        return True

    def flags(self, index: QModelIndex):
        base = super().flags(index)
        return base | Qt.ItemIsEditable

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):
        # 列头文字由 TwoLineHeader 自绘，这里只给行号
        if role == Qt.DisplayRole and orientation == Qt.Vertical:
            return section + 1
        return None

    def refresh(self) -> None:
        """结构变化（增删列、改名）后整体刷新。"""
        self.beginResetModel()
        self.endResetModel()


class WorksheetView(QTableView):
    """带双行列头的表视图。"""

    def __init__(self, dataset: Dataset, parent=None):
        super().__init__(parent)
        self._dataset = dataset
        self._model = WorksheetModel(dataset, self)
        self.setModel(self._model)
        header = TwoLineHeader(lambda: dataset.metas, self)
        self.setHorizontalHeader(header)
        self.verticalHeader().setDefaultSectionSize(22)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableView.SelectItems)
        self.setHorizontalScrollMode(QTableView.ScrollPerPixel)
        self.setVerticalScrollMode(QTableView.ScrollPerPixel)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.horizontalHeader().setStretchLastSection(False)

    @property
    def dataset(self) -> Dataset:
        return self._dataset

    @property
    def model_(self) -> WorksheetModel:
        return self._model

    def refresh(self) -> None:
        self._model.refresh()


def _format_cell(value, for_edit: bool) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)) or pd.isna(value):
        return "" if not for_edit else ""
    if isinstance(value, float):
        # 整数浮点去掉多余的 .0
        return str(int(value)) if value.is_integer() else f"{value:.6g}"
    return str(value)


def _convert(value: str, dtype: str):
    if value == "":
        return float("nan") if dtype != DTYPE_STR else None
    if dtype == "float":
        return float(value)
    if dtype == "int":
        return int(float(value))
    if dtype == DTYPE_DATETIME:
        return pd.to_datetime(value)
    return str(value)
