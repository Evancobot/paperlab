"""M4 打包运行时测试：资源路径、可写数据目录、滚动日志、首启引导状态。"""

import logging
import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from paperlab.core import runtime
from paperlab.app.onboarding import (
    OnboardingWizard, should_show_onboarding, ONBOARD_KEY,
)

app = QApplication.instance() or QApplication([])


class TestRuntimePaths(unittest.TestCase):
    def test_resource_path_under_root(self):
        icon = runtime.resource_path("resources", "app.ico")
        # 源码态图标真实存在；冻结态由 PyInstaller 收集到 _MEIPASS
        self.assertTrue(icon.is_absolute())
        self.assertEqual(icon.name, "app.ico")
        if not runtime.is_frozen():
            self.assertTrue(icon.exists())

    def test_app_data_dir_writable(self):
        data_dir = runtime.app_data_dir()
        self.assertTrue(data_dir.exists())
        probe = data_dir / "_write_probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        self.assertEqual(probe.read_text(encoding="utf-8"), "ok")
        probe.unlink()

    def test_log_dir_under_app_data(self):
        self.assertEqual(runtime.log_dir(), runtime.app_data_dir() / "logs")
        self.assertEqual(runtime.log_file_path(),
                         runtime.log_dir() / "paperlab.log")


class TestLoggingSetup(unittest.TestCase):
    def test_setup_logging_creates_file_and_idempotent(self):
        log_path = runtime.setup_logging()
        self.assertTrue(log_path.exists())
        root = logging.getLogger()
        before = len(root.handlers)
        runtime.setup_logging()  # 重复调用不得叠加 handler
        self.assertEqual(len(root.handlers), before)

        logging.getLogger("paperlab.test").info("打包测试日志行")
        for h in root.handlers:
            h.flush()
        content = log_path.read_text(encoding="utf-8")
        self.assertIn("打包测试日志行", content)


class TestOnboarding(unittest.TestCase):
    def _settings(self) -> QSettings:
        s = QSettings("PaperLab", "UnitTestM4")
        s.remove(ONBOARD_KEY)
        return s

    def test_should_show_before_done(self):
        s = self._settings()
        self.assertTrue(should_show_onboarding(s))

    def test_mark_done_suppresses_onboarding(self):
        s = self._settings()
        wizard = OnboardingWizard(s)
        self.assertEqual(len(wizard.pageIds()), 2)
        wizard.mark_done()
        self.assertTrue(wizard.is_done())
        self.assertFalse(should_show_onboarding(s))
        s.remove(ONBOARD_KEY)


if __name__ == "__main__":
    unittest.main()
