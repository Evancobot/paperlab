"""计算下沉测试：StatsWorker 线程执行统计过程，信号回送结果与错误。"""

from __future__ import annotations

import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from paperlab.core.dataset import Dataset  # noqa: E402
from paperlab.core.worker import StatsWorker  # noqa: E402
from paperlab.stats.golden import build_verify_dataset  # noqa: E402
from paperlab.stats.procedures import ttest  # noqa: E402,F401 导入即注册
from paperlab.stats.registry import run_procedure  # noqa: E402

app = QApplication.instance() or QApplication([])


def _pump_events(ms: int = 100) -> None:
    """驱动事件循环，让排队信号与线程收尾完成。"""
    deadline = ms
    import time

    end = time.monotonic() + deadline / 1000
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


class TestStatsWorker(unittest.TestCase):
    def setUp(self):
        self.ds = build_verify_dataset()
        self.args = {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2,
        }

    def test_worker_delivers_table_on_success(self):
        worker = StatsWorker()
        results = {}
        worker.succeeded.connect(lambda k, table, args: results.update(
            key=k, table=table, args=args))
        finished = []
        worker.finished.connect(lambda k: finished.append(k))

        worker.start("ttest_independent", self.ds, self.args)
        self.assertTrue(worker.busy)
        _pump_events(500)

        self.assertFalse(worker.busy)
        self.assertEqual(results.get("key"), "ttest_independent")
        self.assertEqual(results["table"].title, "独立样本检验")
        # 线程结果必须与同步调用一致
        sync_table = run_procedure("ttest_independent", self.ds, self.args)
        self.assertEqual(results["table"].to_matrix(), sync_table.to_matrix())
        self.assertEqual(finished, ["ttest_independent"])

    def test_worker_reports_failure(self):
        worker = StatsWorker()
        errors = []
        worker.failed.connect(lambda k, msg: errors.append((k, msg)))
        # 不存在的列必然抛异常
        bad_args = {
            "test_variable": "not_exist", "group_variable": "gender",
            "group_1": 1, "group_2": 2,
        }
        worker.start("ttest_independent", self.ds, bad_args)
        _pump_events(500)

        self.assertEqual(len(errors), 1)
        key, msg = errors[0]
        self.assertEqual(key, "ttest_independent")
        self.assertIn("KeyError", msg)
        self.assertFalse(worker.busy)

    def test_busy_guard_rejects_reentry(self):
        worker = StatsWorker()
        worker.start("ttest_independent", self.ds, self.args)
        with self.assertRaises(RuntimeError):
            worker.start("ttest_independent", self.ds, self.args)
        _pump_events(500)
        # 完成后可以再次发起
        worker.start("ttest_independent", self.ds, self.args)
        _pump_events(500)
        self.assertFalse(worker.busy)

    def test_100k_rows_five_procedures_non_blocking(self):
        """10 万行 × 5 过程连续跑：事件循环始终可转，线程不泄漏、不崩溃。"""
        import numpy as np
        import pandas as pd

        rng = np.random.default_rng(1)
        n = 100_000
        big = Dataset.from_dataframe(pd.DataFrame({
            "score": rng.normal(75, 8, n).round(2),
            "hours": rng.normal(8, 2, n).round(2),
            "satisfaction": rng.integers(1, 6, n),
            "gender": rng.choice([1, 2], n),
            "group": rng.choice([1, 2, 3], n),
        }), "big")
        cases = [
            ("descriptives", {"variables": ["score", "hours", "satisfaction"]}),
            ("ttest_independent", {
                "test_variable": "score", "group_variable": "gender",
                "group_1": 1, "group_2": 2}),
            ("one_way_anova", {"dependent": "score", "factor": "group", "post_hoc": "Tukey"}),
            ("correlation", {
                "variables": ["score", "hours", "satisfaction"], "method": "Pearson"}),
            ("linear_regression", {
                "dependent": "score", "independents": ["hours", "satisfaction"]}),
        ]
        for key, args in cases:
            worker = StatsWorker()
            done = []
            worker.succeeded.connect(lambda k, t, a: done.append(k))
            worker.failed.connect(lambda k, msg: self.fail(f"{key} 失败: {msg}"))
            worker.start(key, big, args)
            # busy 期间事件循环必须持续可处理（非阻塞证据）
            ticks = 0
            while worker.busy:
                app.processEvents()
                ticks += 1
                time.sleep(0.002)
            _pump_events(30)
            self.assertEqual(done, [key])
            self.assertGreater(ticks, 0)
            self.assertNotIn(worker, StatsWorker._ALIVE)
        self.assertEqual(StatsWorker._ALIVE, set())


if __name__ == "__main__":
    unittest.main()
