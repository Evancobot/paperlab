"""PyInstaller 打包入口（源码运行仍用 python -m paperlab）。"""

from paperlab.app.main import run

if __name__ == "__main__":
    raise SystemExit(run())
