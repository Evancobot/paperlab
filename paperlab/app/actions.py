"""命令对象：QUndoStack 用的可撤销编辑动作。"""

from __future__ import annotations

from PySide6.QtGui import QUndoCommand  # PySide6: QUndo* 位于 QtGui

from ..core.dataset import Dataset


class EditCellCommand(QUndoCommand):
    def __init__(self, dataset: Dataset, row: int, column_index: int, new_value,
                 view_refresh, description: str = "编辑单元格"):
        super().__init__(description)
        self._ds = dataset
        self._row = row
        self._col = column_index
        self._new = new_value
        self._old = dataset.df.iat[row, column_index]
        self._refresh = view_refresh

    def redo(self) -> None:
        self._ds.set_value(self._row, self._col, self._new)
        self._refresh()

    def undo(self) -> None:
        self._ds.set_value(self._row, self._col, self._old)
        self._refresh()
