"""端到端集成演示：数据 -> 300dpi 图 -> 9 个 P0 统计过程 -> Word 报告 -> .pflab 工程。

运行：.venv\\Scripts\\python.exe -m paperlab.tests.integration_demo
产物输出到项目根的 samples/。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from paperlab.core.dataset import Dataset
from paperlab.core.project import Project
from paperlab.plot.export import export_graph
from paperlab.plot.model import Page, LayerSpec, PlotSpec, AxisSpec
from paperlab.report.builder import Report
from paperlab.report.docx_out import build_docx
from paperlab.stats.procedures import descriptives, frequencies, crosstab, ttest, anova, correlation, regression  # noqa: F401
from paperlab.stats.registry import all_procedures, run_procedure

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def build_dataset() -> Dataset:
    rng = np.random.default_rng(2026)
    n = 160
    gender = rng.choice([1, 2], n)
    method = rng.choice(["A", "B", "C"], n)
    score = (
        72
        + np.where(gender == 1, 2.5, -1.0)
        + np.where(method == "A", 4, np.where(method == "B", 0, -3))
        + rng.normal(0, 8, n)
    )
    df = pd.DataFrame({
        "id": np.arange(1, n + 1),
        "gender": gender,
        "method": method,
        "score": score.round(2),
        "time_min": rng.uniform(5, 30, n).round(1),
        "satisfaction": rng.integers(1, 6, n),
    })
    ds = Dataset.from_dataframe(df, "问卷演示数据")
    ds.meta("gender").long_name = "性别"
    ds.meta("gender").value_labels = {1: "男", 2: "女"}
    ds.meta("gender").measure = "nominal"
    ds.meta("method").long_name = "教学方法"
    ds.meta("method").measure = "nominal"
    ds.meta("score").long_name = "测验成绩"
    ds.meta("score").units = "分"
    ds.meta("time_min").long_name = "作答时长"
    ds.meta("time_min").units = "min"
    ds.meta("satisfaction").long_name = "满意度"
    return ds


def main() -> None:
    SAMPLES.mkdir(exist_ok=True)
    ds = build_dataset()
    ds.df.to_csv(SAMPLES / "demo_data.csv", index=False, encoding="utf-8-sig")

    # 1. 三张 300dpi 图
    pages = {
        "scatter": Page(layers=[LayerSpec(
            x_axis=AxisSpec(label="作答时长", unit="min"),
            y_axis=AxisSpec(label="测验成绩", unit="分"),
            plots=[PlotSpec(chart="scatter", x="time_min", y="score")])]),
        "box": Page(layers=[LayerSpec(
            y_axis=AxisSpec(label="测验成绩", unit="分"),
            plots=[PlotSpec(chart="box", x="method", y="score", group="method")])]),
        "histogram": Page(layers=[LayerSpec(
            x_axis=AxisSpec(label="测验成绩", unit="分"),
            plots=[PlotSpec(chart="histogram", y="score", bins=18)])]),
    }
    images = {}
    for name, page in pages.items():
        images[name] = export_graph(ds, page, SAMPLES / f"fig_{name}.png", dpi=300)

    # 2. P0 统计过程全跑一遍
    print(f"已注册过程 {len(all_procedures())} 个：", [p.key for p in all_procedures()])
    report = Report(title="PaperLab 集成演示报告")
    report.heading("一、描述统计")
    report.add_table(run_procedure("descriptives", ds, {"variables": ["score", "time_min"]}))
    report.heading("二、频数与交叉表")
    report.add_table(run_procedure("frequencies", ds, {"variable": "gender"}))
    report.add_table(run_procedure("crosstab", ds,
                                   {"row_variable": "gender", "col_variable": "method"}))
    report.heading("三、差异检验")
    report.add_table(run_procedure("ttest_independent", ds, {
        "test_variable": "score", "group_variable": "gender",
        "group_1": 1, "group_2": 2}))
    report.add_table(run_procedure("one_way_anova", ds, {
        "dependent": "score", "factor": "method", "post_hoc": "Tukey"}))
    report.heading("四、相关与回归")
    report.add_table(run_procedure("correlation", ds, {
        "variables": ["score", "time_min", "satisfaction"], "method": "Pearson"}))
    report.add_table(run_procedure("linear_regression", ds, {
        "dependent": "score", "independents": ["time_min", "satisfaction"]}))
    report.heading("五、图示")
    report.add_image(str(images["scatter"]), "作答时长与测验成绩散点图")
    report.add_image(str(images["box"]), "不同教学方法成绩箱线图")

    docx_path = build_docx(report, SAMPLES / "demo_report.docx")

    # 3. 工程保存/重载
    project = Project(datasets=[ds], graphs=[_to_dict(p) for p in pages.values()])
    pflab = project.save(SAMPLES / "demo_project.pflab")
    reloaded = Project.load(pflab)
    assert reloaded.datasets[0].n_rows == ds.n_rows
    assert reloaded.datasets[0].meta("gender").value_labels == {1: "男", 2: "女"}
    assert len(reloaded.graphs) == 3

    print("\n产物：")
    for p in sorted(SAMPLES.iterdir()):
        print(f"  {p.name}  ({p.stat().st_size / 1024:.1f} KB)")
    print("\n集成演示全部通过。")


def _to_dict(page: Page) -> dict:
    import json

    return json.loads(page.to_json())


if __name__ == "__main__":
    main()
