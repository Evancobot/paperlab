"""Word 输出：三线表 + 图嵌入 + 脚注。docx -> PDF 走 Word COM（M3）。"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from ..stats.pivot import PivotTable
from .builder import Report


def build_docx(report: Report, path: str | Path) -> Path:
    path = Path(path)
    doc = Document()
    _set_default_font(doc)

    title = doc.add_heading(report.title, level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for block in report.blocks:
        if block.kind == "heading":
            doc.add_heading(str(block.content), level=1)
        elif block.kind == "paragraph":
            doc.add_paragraph(str(block.content))
        elif block.kind == "table":
            if block.caption:
                cap = doc.add_paragraph(f"表  {block.caption}")
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _add_three_line_table(doc, block.content)
            for note in block.content.footnotes:
                p = doc.add_paragraph(note)
                p.runs[0].font.size = Pt(9)
        elif block.kind == "image":
            doc.add_picture(str(block.content), width=Cm(14))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            if block.caption:
                cap = doc.add_paragraph(f"图  {block.caption}")
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.save(path)
    return path


def _set_default_font(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(10.5)
    # 中文回落宋体
    style.element.rPr.rFonts.set(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia", "宋体")


def _add_three_line_table(doc: Document, table: PivotTable) -> None:
    """三线表：顶线、表头下线、底线，去掉所有竖线与内部横线。"""
    matrix = [row for row in table.rows]
    n_rows = len(matrix)
    n_cols = max(len(r) for r in matrix)
    word_table = doc.add_table(rows=n_rows, cols=n_cols)
    word_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    word_table.autofit = True

    # 先清掉默认边框，再只加三条横线
    _clear_borders(word_table)
    for i, row in enumerate(matrix):
        for j, cell in enumerate(row):
            text = cell.text if cell else ""
            word_cell = word_table.cell(i, j)
            word_cell.text = text
            for para in word_cell.paragraphs:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in para.runs:
                    run.font.size = Pt(9)
                    if i < table.n_header_rows:
                        run.bold = True
    _apply_three_lines(word_table, table.n_header_rows)


def _clear_borders(word_table) -> None:
    tbl = word_table._tbl
    tbl_pr = tbl.tblPr
    borders = tbl_pr.find(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblBorders")
    if borders is not None:
        tbl_pr.remove(borders)


def _apply_three_lines(word_table, header_rows: int) -> None:
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    tbl_pr = word_table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    specs = {
        "top": ["single", "12"],                 # 顶线粗
        "bottom": ["single", "12"],              # 底线粗
        "insideH": ["nil", "0"],
        "insideV": ["nil", "0"],
        "left": ["nil", "0"],
        "right": ["nil", "0"],
    }
    for edge, (val, size) in specs.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)
