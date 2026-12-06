"""列属性对话框：编辑 ColumnMeta，字段对齐 SPSS 变量视图 / Origin 列属性。"""

from __future__ import annotations

import json

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit,
    QPlainTextEdit, QVBoxLayout,
)

from ...core.dataset import (
    ColumnMeta, DTYPE_FLOAT, DTYPE_INT, DTYPE_STR, DTYPE_DATETIME,
    MEASURE_SCALE, MEASURE_ORDINAL, MEASURE_NOMINAL,
)


class ColumnMetaDialog(QDialog):
    def __init__(self, meta: ColumnMeta, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"列属性 — {meta.name}")
        self._meta = meta
        self.setMinimumWidth(420)

        self.name_edit = QLineEdit(meta.name)
        self.long_edit = QLineEdit(meta.long_name)
        self.units_edit = QLineEdit(meta.units)
        self.dtype_combo = QComboBox()
        self.dtype_combo.addItems([DTYPE_FLOAT, DTYPE_INT, DTYPE_STR, DTYPE_DATETIME])
        self.dtype_combo.setCurrentText(meta.dtype)
        self.measure_combo = QComboBox()
        self.measure_combo.addItems([MEASURE_SCALE, MEASURE_ORDINAL, MEASURE_NOMINAL])
        self.measure_combo.setCurrentText(meta.measure)
        self.labels_edit = QPlainTextEdit()
        self.labels_edit.setPlaceholderText('每行一个，格式：值=标签，例如 1=男')
        self.labels_edit.setPlainText(
            "\n".join(f"{k}={v}" for k, v in meta.value_labels.items())
        )
        self.missing_edit = QLineEdit(
            ", ".join(str(v) for v in meta.missing)
        )
        self.missing_edit.setPlaceholderText("逗号分隔，例如 99, -99")
        self.formula_edit = QLineEdit(meta.formula)
        self.mask_check = QCheckBox("排除该列（不参与绘图与统计）")
        self.mask_check.setChecked(meta.mask)
        self.comment_edit = QPlainTextEdit(meta.comment)
        self.comment_edit.setMaximumHeight(70)

        form = QFormLayout()
        form.addRow("短名", self.name_edit)
        form.addRow("长名", self.long_edit)
        form.addRow("单位", self.units_edit)
        form.addRow("类型", self.dtype_combo)
        form.addRow("测量尺度", self.measure_combo)
        form.addRow("值标签", self.labels_edit)
        form.addRow("缺失值", self.missing_edit)
        form.addRow("公式", self.formula_edit)
        form.addRow("掩码", self.mask_check)
        form.addRow("注释", self.comment_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def accept(self) -> None:
        try:
            self._meta.long_name = self.long_edit.text().strip()
            self._meta.units = self.units_edit.text().strip()
            self._meta.dtype = self.dtype_combo.currentText()
            self._meta.measure = self.measure_combo.currentText()
            self._meta.value_labels = _parse_labels(self.labels_edit.toPlainText())
            self._meta.missing = _parse_missing(self.missing_edit.text(), self._meta.dtype)
            self._meta.formula = self.formula_edit.text().strip()
            self._meta.mask = self.mask_check.isChecked()
            self._meta.comment = self.comment_edit.toPlainText().strip()
            new_name = self.name_edit.text().strip()
            if new_name and new_name != self._meta.name:
                self._renamed_to = new_name
        except ValueError as exc:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "输入有误", str(exc))
            return
        super().accept()

    def renamed_to(self) -> str | None:
        return getattr(self, "_renamed_to", None)


def _parse_labels(text: str) -> dict:
    labels: dict = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" not in line:
            raise ValueError(f"值标签行格式错误: {line}（应为 值=标签）")
        key, val = line.split("=", 1)
        key = key.strip()
        try:
            key = int(key)
        except ValueError:
            try:
                key = float(key)
            except ValueError:
                pass
        labels[key] = val.strip()
    return labels


def _parse_missing(text: str, dtype: str) -> list:
    parts = [p.strip() for p in text.split(",") if p.strip()]
    out = []
    for p in parts:
        if dtype in (DTYPE_FLOAT, DTYPE_INT):
            out.append(float(p) if dtype == DTYPE_FLOAT else int(float(p)))
        else:
            out.append(p)
    return out
