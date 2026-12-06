"""首启引导：安装后第一次运行弹出两页向导，介绍工作流与数据落点。

完成状态写入 QSettings，正常启动只出现一次；用户也可从帮助菜单重新查看。
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import (
    QWizard, QWizardPage, QLabel, QVBoxLayout,
)

from ..core.runtime import app_data_dir

ONBOARD_KEY = "onboarding_done"


class _IntroPage(QWizardPage):
    def __init__(self) -> None:
        super().__init__()
        self.setTitle("欢迎使用 PaperLab")
        layout = QVBoxLayout(self)
        text = QLabel(
            "PaperLab 是本地论文工作台，把 Origin 的出版级成图与 SPSS 的统计过程\n"
            "统一到一个界面：数据在本地处理，离线可用，不依赖任何网络服务。\n\n"
            "本向导将用两页说明典型工作流，点击“下一步”继续。")
        text.setWordWrap(True)
        text.setTextFormat(Qt.PlainText)
        layout.addWidget(text)


class _WorkflowPage(QWizardPage):
    def __init__(self) -> None:
        super().__init__()
        self.setTitle("三步完成一次分析")
        layout = QVBoxLayout(self)
        text = QLabel(
            "1. 文件 → 导入数据：支持 CSV / Excel / Parquet / SPSS .sav。\n\n"
            "2. 绘图菜单出出版级图（300 dpi 导出）；分析菜单运行 9 个 P0 统计过程，\n"
            "   每个结果自动生成“方法/结果”两段中文解读。\n\n"
            "3. 把结果与图加入报告，用报告顺序管理器一键生成 Word，\n"
            "   装有 Word 时可直接导出 PDF。\n\n"
            f"日志与运行数据位于：{app_data_dir()}")
        text.setWordWrap(True)
        text.setTextFormat(Qt.PlainText)
        layout.addWidget(text)


class OnboardingWizard(QWizard):
    """首启向导；接受外部 settings 便于测试，默认用应用级 QSettings。"""

    def __init__(self, settings: QSettings | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("PaperLab 首启引导")
        self.setWizardStyle(QWizard.ModernStyle)
        self.resize(560, 380)
        self._settings = settings if settings is not None else QSettings("PaperLab", "PaperLab")
        self.addPage(_IntroPage())
        self.addPage(_WorkflowPage())

    def mark_done(self) -> None:
        self._settings.setValue(ONBOARD_KEY, True)

    def is_done(self) -> bool:
        return bool(self._settings.value(ONBOARD_KEY, False, type=bool))


def should_show_onboarding(settings: QSettings | None = None) -> bool:
    """未完成过首启引导时返回 True。"""
    s = settings if settings is not None else QSettings("PaperLab", "PaperLab")
    return not bool(s.value(ONBOARD_KEY, False, type=bool))
