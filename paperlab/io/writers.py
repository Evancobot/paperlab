"""数据导出：csv / xlsx / parquet。"""

from __future__ import annotations

from pathlib import Path

from ..core.dataset import Dataset


def export_dataset(dataset: Dataset, path: str | Path) -> Path:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        dataset.df.to_csv(path, index=False, encoding="utf-8-sig")
    elif ext in (".xlsx", ".xls"):
        dataset.df.to_excel(path, index=False, engine="openpyxl")
    elif ext == ".parquet":
        dataset.df.to_parquet(path, index=False, engine="pyarrow")
    else:
        raise ValueError(f"不支持的导出格式: {ext}")
    return path
