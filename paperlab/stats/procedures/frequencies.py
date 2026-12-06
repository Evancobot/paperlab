"""P0 过程：频数分析（频次、百分比、累计百分比、值标签表头）。"""

from __future__ import annotations

from ..pivot import PivotCell, PivotTable
from ..registry import ParamSpec, PARAM_COLUMN, procedure


@procedure(
    key="frequencies",
    name="频数",
    params=[ParamSpec("variable", "变量", PARAM_COLUMN)],
)
def frequencies(dataset, arguments: dict) -> PivotTable:
    name = arguments["variable"]
    meta = dataset.meta(name)
    series = dataset.df[name]
    counts = series.value_counts(dropna=False).sort_index()

    table = PivotTable(title=f"频数表 — {meta.long_name or name}")
    table.add_row([PivotCell(text=h, is_header=True) for h in
                   ["值", "标签", "频数", "百分比", "累计百分比"]])
    total = int(counts.sum())
    cumulative = 0
    for value, count in counts.items():
        pct = count / total * 100 if total else 0.0
        cumulative += count
        label = "缺失" if _is_na(value) else meta.label_for(value)
        table.add_row([PivotCell(text=v) for v in [
            "" if _is_na(value) else str(value),
            label, str(int(count)), f"{pct:.2f}%",
            f"{cumulative / total * 100:.2f}%" if total else "—",
        ]])
    table.add_row([PivotCell(text=v) for v in ["合计", "", str(total), "100.00%", ""]])
    return table


def _is_na(value) -> bool:
    import math

    return value is None or (isinstance(value, float) and math.isnan(value))
