"""数据导入：csv/txt（编码与分隔符探测）、xlsx、Origin ASCII(.dat)、Stata(.dta)。"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from ..core.dataset import ColumnMeta, Dataset, infer_dtype, infer_measure

ENCODING_CANDIDATES = ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1")
DELIMITER_CANDIDATES = (",", "\t", ";", "|", r"\s+")


def _read_raw_text(path: Path) -> tuple[str, str]:
    """探测编码，返回 (文本, 编码)。"""
    raw = path.read_bytes()
    for enc in ENCODING_CANDIDATES:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def detect_delimiter(sample: str) -> str:
    """用 csv.Sniffer，失败则按首行候选分隔符计数取最多者。"""
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        return dialect.delimiter
    except csv.Error:
        pass
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    best, best_count = ",", 0
    for delim in DELIMITER_CANDIDATES:
        if delim == r"\s+":
            count = len(first_line.split())
            d = r"\s+"
        else:
            count = first_line.count(delim)
            d = delim
        if count > best_count:
            best, best_count = d, count
    return best if best_count > 0 else ","


def read_table(path: str | Path, sheet: str | int = 0) -> Dataset:
    """统一入口，按扩展名分派。"""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".csv", ".txt", ".tsv", ".dat"):
        return _read_delimited(path)
    if ext in (".xlsx", ".xls"):
        return _read_excel(path, sheet)
    if ext == ".dta":
        return _read_stata(path)
    if ext == ".parquet":
        return Dataset.from_dataframe(pd.read_parquet(path), name=path.stem)
    raise ValueError(f"不支持的文件类型: {ext}")


def _read_delimited(path: Path) -> Dataset:
    text, encoding = _read_raw_text(path)
    sample = "\n".join(text.splitlines()[:20])
    delimiter = detect_delimiter(sample)
    df = pd.read_csv(path, sep=delimiter, engine="python", encoding=encoding)
    return Dataset.from_dataframe(df, name=path.stem)


def _read_excel(path: Path, sheet: str | int) -> Dataset:
    df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    return Dataset.from_dataframe(df, name=path.stem)


def _read_stata(path: Path) -> Dataset:
    """pandas 读 Stata，并尽量带出变量标签与值标签。"""
    reader = pd.io.stata.StataReader(str(path))
    df = reader.read()
    ds = Dataset.from_dataframe(df, name=path.stem)
    var_labels = getattr(reader, "variable_labels", lambda: {})()
    value_labels = getattr(reader, "value_labels", lambda: {})()
    for meta in ds.metas:
        if meta.name in var_labels:
            meta.long_name = var_labels[meta.name]
        if meta.name in value_labels:
            labels = value_labels[meta.name]
            meta.value_labels = {k: str(v) for k, v in labels.items()}
            meta.measure = "nominal"
    reader.close()
    return ds


def build_metas_for_dataframe(df: pd.DataFrame) -> list[ColumnMeta]:
    """给外部构造的 DataFrame 生成默认元数据。"""
    metas = []
    for col in df.columns:
        dtype = infer_dtype(df[col])
        metas.append(ColumnMeta(name=str(col), dtype=dtype, measure=infer_measure(dtype)))
    return metas
