"""数据核心：Dataset（pandas DataFrame + ColumnMeta 列表）。

列元数据是 Origin Worksheet 与 SPSS 变量视图两种"方言"的统合点：
绘图取 long_name/units 做轴标题，统计取 measure/value_labels 决定过程与表头。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Any

import numpy as np
import pandas as pd

DTYPE_FLOAT = "float"
DTYPE_INT = "int"
DTYPE_STR = "str"
DTYPE_DATETIME = "datetime"

MEASURE_SCALE = "scale"
MEASURE_ORDINAL = "ordinal"
MEASURE_NOMINAL = "nominal"


def infer_dtype(series: pd.Series) -> str:
    """按 pandas dtype 推断 PaperLab 列类型。"""
    if pd.api.types.is_datetime64_any_dtype(series):
        return DTYPE_DATETIME
    if pd.api.types.is_integer_dtype(series):
        return DTYPE_INT
    if pd.api.types.is_float_dtype(series):
        return DTYPE_FLOAT
    return DTYPE_STR


def infer_measure(dtype: str) -> str:
    """数值默认尺度，文本默认名义。"""
    return MEASURE_SCALE if dtype in (DTYPE_FLOAT, DTYPE_INT, DTYPE_DATETIME) else MEASURE_NOMINAL


@dataclass
class ColumnMeta:
    """一列的完整元数据，字段与计划第 3 节对齐。"""

    name: str
    long_name: str = ""
    units: str = ""
    dtype: str = DTYPE_FLOAT
    measure: str = MEASURE_SCALE
    value_labels: dict[Any, str] = field(default_factory=dict)
    missing: list[Any] = field(default_factory=list)
    formula: str = ""
    mask: bool = False
    comment: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        # JSON 的键只能是字符串，统一序列化
        d["value_labels"] = {str(k): v for k, v in self.value_labels.items()}
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ColumnMeta":
        value_labels = {}
        for k, v in d.get("value_labels", {}).items():
            value_labels[_restore_key(k)] = v
        return cls(
            name=d["name"],
            long_name=d.get("long_name", ""),
            units=d.get("units", ""),
            dtype=d.get("dtype", DTYPE_FLOAT),
            measure=d.get("measure", MEASURE_SCALE),
            value_labels=value_labels,
            missing=d.get("missing", []),
            formula=d.get("formula", ""),
            mask=d.get("mask", False),
            comment=d.get("comment", ""),
        )

    def label_for(self, value: Any) -> str:
        """值 -> 值标签；找不到时返回原值字符串（SPSS 表头印"男/女"而非 1/2）。"""
        if value in self.value_labels:
            return self.value_labels[value]
        if isinstance(value, float) and not math.isnan(value):
            if int(value) in self.value_labels:
                return self.value_labels[int(value)]
        return str(value)

    def axis_title(self) -> str:
        """绘图轴标题：长名（单位），缺长名时退短名。"""
        base = self.long_name or self.name
        return f"{base} ({self.units})" if self.units else base


def _restore_key(key: str) -> Any:
    """JSON 字符串键还原为数值键。"""
    try:
        i = int(key)
        return i
    except (TypeError, ValueError):
        pass
    try:
        return float(key)
    except (TypeError, ValueError):
        return key


class Dataset:
    """一张工作表：数据帧 + 与列一一对应的元数据。"""

    def __init__(self, df: pd.DataFrame | None = None, name: str = "DataSet1",
                 metas: list[ColumnMeta] | None = None):
        self.name = name
        self._df = df if df is not None else pd.DataFrame()
        if metas is not None:
            self._metas = list(metas)
        else:
            self._metas = [self._default_meta(col) for col in self._df.columns]
        self._sync_renames()

    # ---- 基础属性 -------------------------------------------------
    @property
    def df(self) -> pd.DataFrame:
        return self._df

    @property
    def n_rows(self) -> int:
        return len(self._df)

    @property
    def n_cols(self) -> int:
        return len(self._df.columns)

    @property
    def columns(self) -> list[str]:
        return [str(c) for c in self._df.columns]

    @property
    def metas(self) -> list[ColumnMeta]:
        return self._metas

    def meta(self, column: str | int) -> ColumnMeta:
        idx = column if isinstance(column, int) else self.columns.index(column)
        return self._metas[idx]

    def series(self, column: str | int) -> pd.Series:
        if isinstance(column, int):
            return self._df.iloc[:, column]
        return self._df[column]

    # ---- 列操作 ---------------------------------------------------
    def add_column(self, name: str, data: Any = np.nan, meta: ColumnMeta | None = None) -> None:
        name = self._unique_name(name)
        self._df[name] = data
        if meta is None:
            meta = self._default_meta(name)
        else:
            meta.name = name
            if not meta.dtype:
                meta.dtype = infer_dtype(self._df[name])
        self._metas.append(meta)

    def remove_column(self, column: str | int) -> None:
        idx = column if isinstance(column, int) else self.columns.index(column)
        name = self.columns[idx]
        self._df = self._df.drop(columns=[name])
        del self._metas[idx]

    def rename_column(self, old: str, new: str) -> None:
        if new != old and new in self.columns:
            raise ValueError(f"列名已存在: {new}")
        self._df = self._df.rename(columns={old: new})
        self._sync_renames()

    def set_value(self, row: int, column: str | int, value: Any) -> None:
        col = self.columns[column] if isinstance(column, int) else column
        self._df.iat[row, self.columns.index(col)] = value

    # ---- 缺失值与筛选 ---------------------------------------------
    def missing_mask(self, column: str | int) -> pd.Series:
        """系统缺失（NaN/NaT）与用户自定义缺失的合并掩码。"""
        s = self.series(column)
        mask = s.isna()
        user = self.meta(column).missing
        if user:
            mask = mask | s.isin(user)
        return mask

    def analysis_frame(self) -> pd.DataFrame:
        """供统计/绘图使用的数据：排除被 mask 的列，用户缺失值转 NaN。"""
        frame = self._df.copy()
        for meta in self._metas:
            if meta.mask:
                frame = frame.drop(columns=[meta.name])
                continue
            if meta.missing and meta.name in frame.columns:
                frame.loc[frame[meta.name].isin(meta.missing), meta.name] = np.nan
        return frame

    def query(self, expr: str) -> "Dataset":
        """按 pandas query 表达式返回筛选后的新 Dataset（元数据共享副本）。"""
        sub = self._df.query(expr).reset_index(drop=True)
        return Dataset(sub, name=f"{self.name}_sub",
                       metas=[ColumnMeta.from_dict(m.to_dict()) for m in self._metas])

    # ---- 序列化 ---------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "columns": [m.to_dict() for m in self._metas],
        }

    @classmethod
    def from_dataframe(cls, df: pd.DataFrame, name: str = "DataSet1") -> "Dataset":
        return cls(df, name=name)

    # ---- 内部 -----------------------------------------------------
    def _default_meta(self, column: str) -> ColumnMeta:
        dtype = infer_dtype(self._df[column])
        return ColumnMeta(name=str(column), dtype=dtype, measure=infer_measure(dtype))

    def _sync_renames(self) -> None:
        """df 列被外部改名后，把新名字同步回元数据。"""
        for meta, col in zip(self._metas, self._df.columns):
            meta.name = str(col)

    def _unique_name(self, name: str) -> str:
        existing = set(self.columns)
        if name not in existing:
            return name
        i = 1
        while f"{name}{i}" in existing:
            i += 1
        return f"{name}{i}"
