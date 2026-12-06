"""报告顺序管理器：调整草稿条目顺序，一键导出 docx / PDF。

操作对象是 report.assembler.ReportDraft（逻辑条目），管理器只负责呈现与排序，
真正的文档生成在草稿的 export_* 里完成。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from ...bridge.word_com import WordNotAvailableError
from ...report.assembler import ReportDraft

DOCX_FILTER = "Word 文档 (*.docx)"
PDF_FILTER = "PDF 文档 (*.pdf)"


class ReportManagerDialog(QDialog):
    def __init__(self, draft: ReportDraft, parent=None):
        super().__init__(parent)
        self._draft = draft
        self.setWindowTitle("报告顺序管理器")
        self.resize(620, 520)

        self._title_edit = QLineEdit(draft.title)
        self._title_edit.textChanged.connect(self._on_title_changed)

        self._list = QListWidget()
        self._list.currentRowChanged.connect(self._update_buttons)
        self._list.itemDoubleClicked.connect(lambda: self._move(-1) if False else None)

        # 排序按钮列
        btn_up = QPushButton("上移")
        btn_down = QPushButton("下移")
        btn_remove = QPushButton("删除")
        btn_clear = QPushButton("清空")
        btn_up.clicked.connect(lambda: self._move(-1))
        btn_down.clicked.connect(lambda: self._move(1))
        btn_remove.clicked.connect(self._remove)
        btn_clear.clicked.connect(self._clear)
        self._order_buttons = (btn_up, btn_down, btn_remove)

        order_box = QVBoxLayout()
        for b in (btn_up, btn_down, btn_remove, btn_clear):
            order_box.addWidget(b)
        order_box.addStretch(1)

        list_row = QHBoxLayout()
        list_row.addWidget(self._list, stretch=1)
        list_row.addLayout(order_box)

        btn_docx = QPushButton("导出 Word（.docx）")
        btn_pdf = QPushButton("导出 PDF（经 Word）")
        btn_docx.clicked.connect(self._export_docx)
        btn_pdf.clicked.connect(self._export_pdf)

        close_buttons = QDialogButtonBox(QDialogButtonBox.Close)
        close_buttons.rejected.connect(self.reject)
        close_buttons.button(QDialogButtonBox.Close).clicked.connect(self.accept)

        export_row = QHBoxLayout()
        export_row.addWidget(btn_docx)
        export_row.addWidget(btn_pdf)
        export_row.addStretch(1)
        export_row.addWidget(close_buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("报告标题："))
        layout.addWidget(self._title_edit)
        layout.addWidget(QLabel("报告内容（按以下顺序出稿）："))
        layout.addLayout(list_row)
        layout.addLayout(export_row)

        self._refresh()

    # ---- 草稿同步 -------------------------------------------------
    @property
    def draft(self) -> ReportDraft:
        return self._draft

    def refresh_from_draft(self) -> None:
        self._refresh()

    def _on_title_changed(self, text: str) -> None:
        self._draft.title = text.strip() or "分析报告"

    def _refresh(self, select: int | None = None) -> None:
        self._list.clear()
        for item in self._draft.items:
            self._list.addItem(QListWidgetItem(item.display_text))
        if not self._draft.items:
            placeholder = QListWidgetItem("（暂无内容：先在“分析”里把结果加入报告）")
            placeholder.setFlags(Qt.NoItemFlags)
            self._list.addItem(placeholder)
        if select is not None and 0 <= select < self._list.count():
            self._list.setCurrentRow(select)
        self._update_buttons()

    def _current_index(self) -> int:
        row = self._list.currentRow()
        # 空草稿时列表里有一个占位项，索引会越界到草稿
        return row if 0 <= row < len(self._draft.items) else -1

    def _update_buttons(self) -> None:
        idx = self._current_index()
        has_item = idx >= 0
        for b in self._order_buttons:
            b.setEnabled(has_item)

    def _move(self, delta: int) -> None:
        idx = self._current_index()
        if idx < 0:
            return
        target = idx + delta
        if delta < 0:
            self._draft.move_up(idx)
        else:
            self._draft.move_down(idx)
        # 移动后让被操作项保持选中
        self._refresh(select=max(0, min(target, len(self._draft.items) - 1)))

    def _remove(self) -> None:
        idx = self._current_index()
        if idx >= 0:
            self._draft.remove(idx)
            self._refresh(select=min(idx, len(self._draft.items) - 1))

    def _clear(self) -> None:
        if self._draft.items and QMessageBox.question(
            self, "清空报告", "确定清空全部报告内容？") == QMessageBox.Yes:
            self._draft.clear()
            self._refresh()

    # ---- 导出 -----------------------------------------------------
    def _require_content(self) -> bool:
        if not self._draft.items:
            QMessageBox.information(self, "报告为空", "请先把分析结果或图加入报告。")
            return False
        return True

    def _export_docx(self) -> None:
        if not self._require_content():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 Word", self._default_stem() + ".docx", DOCX_FILTER)
        if not path:
            return
        try:
            out = self._draft.export_docx(Path(path))
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
            return
        QMessageBox.information(self, "导出完成", f"已生成：\n{out}")

    def _export_pdf(self) -> None:
        if not self._require_content():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 PDF", self._default_stem() + ".pdf", PDF_FILTER)
        if not path:
            return
        try:
            docx_path, pdf_path = self._draft.export_pdf(Path(path))
        except WordNotAvailableError as exc:
            QMessageBox.warning(
                self, "PDF 不可用",
                f"{exc}\n\n已保留 Word 文档，可在本机 Word 中另存为 PDF。")
            return
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
            return
        QMessageBox.information(
            self, "导出完成", f"已生成：\n{pdf_path}\n（同时保留 {docx_path.name}）")

    def _default_stem(self) -> str:
        return self._draft.title or "分析报告"
