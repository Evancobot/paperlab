"""M2 对表基线：固定数据集 + 参考值。

SPSS 无法在本环境自动执行，因此采用双保险：
1. 数据集与参考值固化，用户可把 tests/data/spss_verify.csv 导入 SPSS 复跑对表；
2. 参考值由 scipy/statsmodels 以独立路径计算并固化，回归测试守住 1e-4，
   一旦有人改动过程公式导致偏差立即失败。
真实 SPSS 对表结果待用户回填 SPSS_* 字段后可做字面比对。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..core.dataset import Dataset

DATA_DIR = Path(__file__).resolve().parents[1] / "tests" / "data"
VERIFY_CSV = DATA_DIR / "spss_verify.csv"
SEED = 20261206
N = 120


def build_verify_dataset() -> Dataset:
    """三组被试、两水平性别，成绩带组间真实差异，供 t/ANOVA/回归共用。"""
    rng = np.random.default_rng(SEED)
    gender = rng.choice([1, 2], N)
    group = rng.choice([1, 2, 3], N)
    group_effect = np.choose(group - 1, [0.0, 3.5, 7.0])
    gender_effect = np.where(gender == 1, 1.5, -1.5)
    score = 70.0 + group_effect + gender_effect + rng.normal(0, 6.0, N)
    hours = np.clip(rng.normal(8.0, 2.5, N) + group_effect * 0.4, 0.5, None)
    satisfaction = np.clip(np.round(score / 20 + rng.normal(0, 0.4, N)), 1, 5).astype(int)
    df = pd.DataFrame({
        "id": np.arange(1, N + 1),
        "gender": gender,
        "group": group,
        "score": score.round(3),
        "hours": hours.round(2),
        "satisfaction": satisfaction,
    })
    ds = Dataset.from_dataframe(df, "spss_verify")
    ds.meta("gender").long_name = "性别"
    ds.meta("gender").value_labels = {1: "男", 2: "女"}
    ds.meta("gender").measure = "nominal"
    ds.meta("group").long_name = "分组"
    ds.meta("group").value_labels = {1: "对照", 2: "实验A", 3: "实验B"}
    ds.meta("group").measure = "nominal"
    ds.meta("score").long_name = "测验成绩"
    ds.meta("score").units = "分"
    ds.meta("hours").long_name = "学习时长"
    ds.meta("hours").units = "h"
    ds.meta("satisfaction").long_name = "满意度"
    return ds


def ensure_verify_csv() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not VERIFY_CSV.exists():
        build_verify_dataset().df.to_csv(VERIFY_CSV, index=False, encoding="utf-8-sig")
    return VERIFY_CSV
