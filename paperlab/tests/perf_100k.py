"""M0 验收：10 万行 × 30 列 CSV 打开耗时与工程保存/恢复。

运行：.venv\\Scripts\\python.exe -m paperlab.tests.perf_100k
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from paperlab.core.project import Project
from paperlab.io.readers import read_table

ROWS = 100_000
COLS = 30
LIMIT_SECONDS = 5.0


def main() -> None:
    rng = np.random.default_rng(7)
    cols = {f"var_{i:02d}": rng.normal(size=ROWS) for i in range(COLS)}
    df = pd.DataFrame(cols)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        csv_path = tmp / "big.csv"
        df.to_csv(csv_path, index=False)

        t0 = time.perf_counter()
        ds = read_table(csv_path)
        open_seconds = time.perf_counter() - t0
        assert ds.n_rows == ROWS and ds.n_cols == COLS

        t0 = time.perf_counter()
        project = Project(datasets=[ds])
        pflab = project.save(tmp / "big.pflab")
        save_seconds = time.perf_counter() - t0

        t0 = time.perf_counter()
        loaded = Project.load(pflab)
        load_seconds = time.perf_counter() - t0
        assert loaded.datasets[0].n_rows == ROWS

        print(f"CSV 打开: {open_seconds:.2f}s (验收 <= {LIMIT_SECONDS}s) "
              f"{'PASS' if open_seconds <= LIMIT_SECONDS else 'FAIL'}")
        print(f"工程保存: {save_seconds:.2f}s ｜ 工程大小: {pflab.stat().st_size / 1e6:.1f} MB")
        print(f"工程加载: {load_seconds:.2f}s ｜ 行数校验: {loaded.datasets[0].n_rows}")


if __name__ == "__main__":
    main()
