"""过程参数对话框：按 registry 的 ParamSpec schema 自动生成，无需为每个过程写界面。

类型映射：
- column  -> 单列下拉（列名，显示"长名(短名)"）
- columns -> 多选列（QListWidget + 复选）
- choice  -> 下拉（choices）
- number  -> 数字输入（QDoubleSpinBox，支持整数/浮点）
- bool    -> 勾选框
对话框负责收集参数并做必填校验，输出 dict 直接喂 run_procedure。
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget,
)

from ...core.dataset import Dataset
from ...stats.registry import (
    PARAM_BOOL, PARAM_CHOICE, PARAM_COLUMN, PARAM_COLUMNS, PARAM_NUMBER,
    ProcedureSpec,
)


class _ColumnMultiSelect(QListWidget):
    """复选列列表，紧凑高度。"""

    def __init__(self, names: list[str], parent=None):
        super().__init__(parent)
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.addItem(item)
        self.setMaximumHeight(132)

    def selected_columns(self) -> list[str]:
        return [self.item(i).text() for i in range(self.count())
                if self.item(i).checkState() == Qt.Checked]

    def set_selected(self, names: list[str]) -> None:
        wanted = set(names)
        for i in range(self.count()):
            self.item(i).setCheckState(Qt.Checked if self.item(i).text() in wanted
                                       else Qt.Unchecked)


class ProcedureDialog(QDialog):
    """由 ProcedureSpec 自动生成的参数对话框。"""

    def __init__(self, spec: ProcedureSpec, dataset: Dataset, parent=None):
        super().__init__(parent)
        self._spec = spec
        self._dataset = dataset
        self.setWindowTitle(spec.name)
        self.setMinimumWidth(400)
        # 控件字典：param key -> 控件
        self._widgets: dict[str, QWidget] = {}

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        for param in spec.params:
            widget = self._build_widget(param)
            self._widgets[param.key] = widget
            label = param.label
            if param.help_text:
                label = f"{param.label}（{param.help_text}）"
            if param.ptype == PARAM_COLUMNS:
                # 多选列表自带高度，标签放上方更自然
                form.addRow(QLabel(label))
                form.addRow(widget)
            else:
                form.addRow(label, widget)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    # ---- 控件构建 -------------------------------------------------

    def _column_display(self, name: str) -> str:
        meta = self._dataset.meta(name)
        return f"{meta.long_name}（{name}）" if meta.long_name else name

    def _build_widget(self, param) -> QWidget:
        names = list(self._dataset.df.columns)

        if param.ptype == PARAM_COLUMN:
            combo = QComboBox()
            for name in names:
                combo.addItem(self._column_display(name), name)
            if param.default is not None and param.default in names:
                combo.setCurrentIndex(names.index(param.default))
            return combo

        if param.ptype == PARAM_COLUMNS:
            return _ColumnMultiSelect(names)

        if param.ptype == PARAM_CHOICE:
            combo = QComboBox()
            combo.addItems(param.choices)
            if param.default is not None:
                combo.setCurrentText(str(param.default))
            return combo

        if param.ptype == PARAM_NUMBER:
            spin = QDoubleSpinBox()
            spin.setRange(-1e12, 1e12)
            spin.setDecimals(6)
            spin.setGroupSeparatorShown(False)
            if param.default is not None:
                spin.setValue(float(param.default))
            return spin

        if param.ptype == PARAM_BOOL:
            check = QCheckBox()
            check.setChecked(bool(param.default))
            return check

        # 兜底：未知类型给文本框
        from PySide6.QtWidgets import QLineEdit

        edit = QLineEdit("" if param.default is None else str(param.default))
        return edit

    # ---- 取值与校验 -----------------------------------------------

    def _on_accept(self) -> None:
        try:
            self._arguments = self.collect_arguments()
        except ValueError as exc:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "参数不完整", str(exc))
            return
        self.accept()

    def collect_arguments(self) -> dict:
        args: dict = {}
        for param in self._spec.params:
            widget = self._widgets[param.key]
            value = self._read_widget(param.ptype, widget)
            if param.required and value in (None, "", []):
                raise ValueError(f"请填写必填参数：{param.label}")
            args[param.key] = value
        return args

    def _read_widget(self, ptype: str, widget: QWidget):
        if ptype == PARAM_COLUMN:
            return widget.currentData()
        if ptype == PARAM_COLUMNS:
            return widget.selected_columns()
        if ptype == PARAM_CHOICE:
            return widget.currentText()
        if ptype == PARAM_NUMBER:
            value = widget.value()
            # 整数值参数（如分组值）返回 int，与数据集 dtype 匹配
            return int(value) if float(value).is_integer() else value
        if ptype == PARAM_BOOL:
            return widget.isChecked()
        return widget.text().strip()
