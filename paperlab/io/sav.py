"""SPSS .sav 往返：值标签、变量标签、测量尺度、用户缺失值尽量不丢。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

from ..core.dataset import (
    ColumnMeta,
    Dataset,
    MEASURE_NOMINAL,
    MEASURE_ORDINAL,
    MEASURE_SCALE,
)

_SPSS_MEASURE = {
    MEASURE_SCALE: "scale",
    MEASURE_ORDINAL: "ordinal",
    MEASURE_NOMINAL: "nominal",
}


def read_sav(path: str | Path) -> Dataset:
    path = Path(path)
    df, meta = pyreadstat.read_sav(str(path), user_missing=True)
    labels = dict(zip(meta.column_names, meta.column_labels or []))
    value_labels = meta.variable_value_labels or {}
    measures = getattr(meta, "variable_measure", None) or {}
    missing_ranges = getattr(meta, "missing_ranges", None) or {}

    metas: list[ColumnMeta] = []
    for name in meta.column_names:
        series = df[name]
        from ..core.dataset import infer_dtype, infer_measure

        cm = ColumnMeta(
            name=name,
            long_name=labels.get(name) or "",
            dtype=infer_dtype(series),
            measure=(measures.get(name) or infer_measure(infer_dtype(series))),
            value_labels=dict(value_labels.get(name, {})),
        )
        cm.missing = _extract_missing(missing_ranges.get(name))
        metas.append(cm)
    return Dataset(df, name=path.stem, metas=metas)


def write_sav(dataset: Dataset, path: str | Path) -> Path:
    path = Path(path)
    df = dataset.df.copy()

    column_labels = [m.long_name or m.name for m in dataset.metas]
    variable_value_labels = {
        m.name: {k: str(v) for k, v in m.value_labels.items()}
        for m in dataset.metas if m.value_labels
    }
    variable_measure = {m.name: _SPSS_MEASURE.get(m.measure, "scale") for m in dataset.metas}
    missing_ranges = _build_missing_ranges(dataset)

    pyreadstat.write_sav(
        df,
        str(path),
        column_labels=column_labels,
        variable_value_labels=variable_value_labels or None,
        variable_measure=variable_measure,
        missing_ranges=missing_ranges or None,
    )
    return path


def _extract_missing(ranges) -> list:
    """pyreadstat 的 missing_ranges -> 离散缺失值列表（range 型取端点）。"""
    if not ranges:
        return []
    out: list = []
    for item in ranges:
        lo, hi = item.get("lo"), item.get("hi")
        if lo is None:
            continue
        if lo == hi or hi is None:
            out.append(lo)
        else:
            out.extend([lo, hi])
    return out


def _build_missing_ranges(dataset: Dataset) -> dict:
    ranges: dict = {}
    for m in dataset.metas:
        if not m.missing:
            continue
        numeric = [v for v in m.missing if isinstance(v, (int, float, np.integer, np.floating))]
        if numeric:
            ranges[m.name] = [
                {"hi": float(v), "lo": float(v), "missing_type": "discrete"} for v in numeric
            ]
    return ranges
