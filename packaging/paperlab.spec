# -*- mode: python ; coding: utf-8 -*-
"""PaperLab 的 PyInstaller onedir 配置。

构建命令（项目根目录）：
    .venv\\Scripts\\pyinstaller.exe packaging\\paperlab.spec --noconfirm
产物：dist\\PaperLab\\PaperLab.exe
"""

import os
from PyInstaller.utils.hooks import collect_submodules

project_root = os.path.abspath(os.path.join(os.getcwd()))

# 统计过程虽由显式 import 触发注册，这里仍显式收集，防止后续改成动态加载时漏包
hiddenimports = collect_submodules("paperlab.stats.procedures") + [
    "paperlab.app.onboarding",
    "paperlab.core.runtime",
]

# Qt 冗余大件：本应用只用 Widgets，绘图走 matplotlib，不需要 QML/3D/图表/WebEngine。
# 注意：不要排除 unittest/pydoc/tkinter 等标准库——pyparsing、pyarrow 等会间接导入，
# 误伤会导致冻结后 ModuleNotFoundError（实测踩坑）。
excludes = [
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput",
    "PySide6.QtCharts", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning",
    "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort",
    "PySide6.QtWebSockets",
]

# 只保留简体中文 Qt 翻译（qt_zh_CN.qm），其余 qt_*.qm 语言包剔除，压体积
def _keep_zh_translations(item):
    # PyInstaller 6.x 的 datas 项为 (目标路径, 源路径, 类型) 三元组
    normalized = item[0].replace("\\", "/")
    if "/translations/" not in normalized:
        return True
    base = os.path.basename(normalized).lower()
    if "qt_" in base:
        return "zh_cn" in base
    return True


a = Analysis(
    [os.path.join(project_root, "launcher.py")],
    pathex=[project_root],
    binaries=[],
    datas=[
        (os.path.join(project_root, "paperlab", "resources", "app.ico"),
         os.path.join("paperlab", "resources")),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

# 二次过滤翻译资源（Analysis 的 datas 已含 PySide6 hook 收集的 .qm）
a.datas = [x for x in a.datas if _keep_zh_translations(x)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PaperLab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(project_root, "paperlab", "resources", "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="PaperLab",
)
