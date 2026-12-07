"""把 PivotTable 结果翻成论文可用的"方法/结果"两段中文。

约定：方法段描述用了什么检验与判据；结果段引用均值/t/F/r/p 等关键数字，
p<0.001 用 "<0.001" 表达，符合中文社科/医学期刊惯例。
"""

from __future__ import annotations

from dataclasses import dataclass

from .pivot import PivotTable


@dataclass
class Narrative:
    method: str
    result: str

    def as_text(self) -> str:
        return f"方法：{self.method}\n结果：{self.result}"


def _v(table: PivotTable, row: int, col: int) -> str:
    cell = table.rows[row][col]
    return cell.text if cell else ""


def _f(text: str) -> float:
    return float(text.replace("*", "").rstrip("%"))


def _p(text: str) -> str:
    p = float(text)
    return "<0.001" if p < 0.001 else f"= {float(text):.3f}".replace("= ", "=")


def _sig(p_text: str) -> bool:
    return float(p_text) < 0.05


def build_narrative(key: str, table: PivotTable, arguments: dict) -> Narrative:
    handler = _HANDLERS.get(key)
    if handler is None:
        return Narrative(
            method=f"采用 {table.title} 对数据进行分析。",
            result="该过程暂不支持自动文字解读，请参照输出表。",
        )
    return handler(table, arguments)


# ---- 各过程 -----------------------------------------------------

def _descriptives(table: PivotTable, args: dict) -> Narrative:
    vars_ = args.get("variables", [])
    method = f"对 {('、'.join(vars_)) or '各变量'} 进行描述性统计，报告样本量、均值与标准差。"
    parts = []
    for row in table.rows[1:]:
        if not row[0].text:
            continue
        parts.append(f"{row[0].text}（N={row[1].text}，M={row[3].text}，SD={row[4].text}）")
    result = "各变量描述统计如下：" + "；".join(parts) + "。"
    return Narrative(method, result)


def _frequencies(table: PivotTable, args: dict) -> Narrative:
    name = args.get("variable", "变量")
    method = f"对 {name} 进行频数分析，报告各类别频数与构成比。"
    detail = [f"{r[1].text or r[0].text} {r[2].text} 例（{r[3].text}）"
              for r in table.rows[1:-1] if r[0].text or r[1].text]
    return Narrative(method, f"{name} 的分布为：" + "，".join(detail) + "。")


def _crosstab(table: PivotTable, args: dict) -> Narrative:
    method = (f"以 {args.get('row_variable','行变量')} 与 {args.get('col_variable','列变量')} "
              "构建交叉表，采用 Pearson 卡方检验分析关联。")
    chi_row = next((r for r in table.rows if r and r[0].text == "Pearson 卡方"), None)
    if chi_row is None:
        return Narrative(method, "卡方检验未产出结果。")
    vals = " ".join(c.text for c in chi_row[1:4])
    p = chi_row[3].text.split("p=")[-1]
    verdict = "差异具有统计学意义" if _sig(p) else "差异无统计学意义"
    return Narrative(method, f"Pearson {vals}，{verdict}（p{_p(p)}）。")


def _ttest_independent(table: PivotTable, args: dict) -> Narrative:
    method = ("采用独立样本 t 检验比较两组均值差异，先以 Levene 检验判断方差齐性，"
              "p≥0.05 采用等方差结果，否则采用 Welch 校正结果。")
    r = table.rows[1]
    lev_p, t, df, p, diff = _v(table, 1, 2), _v(table, 1, 3), _v(table, 1, 4), \
        _v(table, 1, 5), _v(table, 1, 6)
    verdict = "差异具有统计学意义" if _sig(p) else "差异无统计学意义"
    return Narrative(
        method,
        f"Levene 检验 p{_p(lev_p)}，{r[0].text}；t({_fmt_df(df)})={t}，"
        f"均值差={diff}，p{_p(p)}，{verdict}。",
    )


def _ttest_one(table: PivotTable, args: dict) -> Narrative:
    r = table.rows[1]
    method = f"采用单样本 t 检验，将 {args.get('variable','变量')} 与检验值 {r[3].text} 比较。"
    p = r[6].text
    verdict = "差异具有统计学意义" if _sig(p) else "差异无统计学意义"
    return Narrative(method, f"t({r[5].text})={r[4].text}，均值={r[2].text}，p{_p(p)}，{verdict}。")


def _ttest_paired(table: PivotTable, args: dict) -> Narrative:
    r = table.rows[1]
    method = "采用配对样本 t 检验比较同一组对象两次测量的均值差异。"
    p = r[6].text
    verdict = "差异具有统计学意义" if _sig(p) else "差异无统计学意义"
    return Narrative(method,
                     f"配对均值差={r[2].text}，t({r[5].text})={r[4].text}，p{_p(p)}，{verdict}。")


def _anova(table: PivotTable, args: dict) -> Narrative:
    method = (f"采用单因素方差分析比较 {args.get('factor','因子')} 不同水平下 "
              f"{args.get('dependent','因变量')} 的差异，"
              f"事后检验采用 {args.get('post_hoc','LSD')} 法。")
    between = table.rows[1]
    f, p = between[4].text, between[5].text
    verdict = "各组均值差异具有统计学意义" if _sig(p) else "各组均值差异无统计学意义"
    return Narrative(method, f"F({between[2].text}, {table.rows[2][2].text})={f}，p{_p(p)}，{verdict}。")


def _correlation(table: PivotTable, args: dict) -> Narrative:
    method_name = args.get("method", "Pearson")
    method = f"采用 {method_name} 相关分析考察变量间线性关联，双侧检验。"
    vars_ = args.get("variables", [])
    parts = []
    for i, row in enumerate(table.rows[1:], start=1):
        for j in range(1, len(row)):
            if j <= i:
                continue
            text = row[j].text
            if not text or text == "1":
                continue
            r_val = text.rstrip("*")
            mark = "（显著）" if text.endswith("*") else ""
            parts.append(f"{vars_[i-1]} 与 {vars_[j-1]} 的 r={r_val}{mark}")
    result = "；".join(parts) + "。" if parts else "变量间相关见输出表。"
    return Narrative(method, result)


def _regression(table: PivotTable, args: dict) -> Narrative:
    method = (f"以 {args.get('dependent','因变量')} 为因变量，"
              f"{'、'.join(args.get('independents', []))} 为自变量建立多元线性回归（OLS）。")
    summary = table.rows[1]
    r2, n = summary[1].text, summary[4].text
    # rows[3] 是 ANOVA 表头，rows[4]=回归行，rows[5]=残差行
    anova = table.rows[4]
    f, p = anova[4].text, anova[5].text
    verdict = "回归模型整体显著" if _sig(p) else "回归模型整体不显著"
    return Narrative(method,
                     f"R²={r2}，N={n}，F({anova[2].text}, {table.rows[5][2].text})={f}，"
                     f"p{_p(p)}，{verdict}。")


def _normality(table: PivotTable, args: dict) -> Narrative:
    method = ("采用 Shapiro-Wilk 检验与单样本 Kolmogorov-Smirnov 检验考察各变量的正态性，"
              "以 p<0.05 为拒绝正态分布原假设的判据。")
    parts = []
    for row in table.rows[1:]:
        name, n = row[0].text, row[1].text
        sw_p, ks_p = row[4].text, row[7].text
        if sw_p == "—":
            parts.append(
                f"{name}（N={n}）样本量超出 Shapiro-Wilk 适用范围，"
                + ("不满足" if _sig(ks_p) else "满足")
                + f"正态性（K-S p{_p(ks_p)}）"
            )
            continue
        normal = not _sig(sw_p) and not _sig(ks_p)
        parts.append(
            f"{name}（N={n}）"
            + ("满足" if normal else "不满足")
            + f"正态性（Shapiro-Wilk p{_p(sw_p)}，K-S p{_p(ks_p)}）"
        )
    return Narrative(method, "；".join(parts) + "。")


def _fmt_df(df_text: str) -> str:
    """整数自由度去掉 .0。"""
    val = float(df_text)
    return str(int(val)) if val.is_integer() else f"{val:.2f}"


_HANDLERS = {
    "descriptives": _descriptives,
    "frequencies": _frequencies,
    "crosstab": _crosstab,
    "ttest_independent": _ttest_independent,
    "ttest_one_sample": _ttest_one,
    "ttest_paired": _ttest_paired,
    "one_way_anova": _anova,
    "correlation": _correlation,
    "linear_regression": _regression,
    "normality": _normality,
}
