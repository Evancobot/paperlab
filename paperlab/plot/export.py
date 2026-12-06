"""图形导出：png/tiff/pdf/svg/eps，控制 dpi、物理尺寸与字体嵌入。"""

from __future__ import annotations

from pathlib import Path

from ..core.dataset import Dataset
from .model import Page
from .render_mpl import render_page

SUPPORTED_FORMATS = (".png", ".tif", ".tiff", ".pdf", ".svg", ".eps")


def export_graph(dataset: Dataset, page: Page, path: str | Path, dpi: int = 300) -> Path:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise ValueError(f"不支持的导出格式 {ext}，可选: {', '.join(SUPPORTED_FORMATS)}")
    fig = render_page(dataset, page)
    save_kwargs = {"dpi": dpi}
    if ext in (".png", ".tif", ".tiff"):
        save_kwargs["pil_kwargs"] = {"compression": "tiff_lzw"} if ext != ".png" else {}
    fig.savefig(path, **save_kwargs)
    import matplotlib.pyplot as plt

    plt.close(fig)
    return path
