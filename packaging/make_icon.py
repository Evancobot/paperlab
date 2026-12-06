"""生成 PaperLab 应用图标 app.ico（纯 Pillow，无外部素材）。

设计：深蓝圆角底 + 白色衬线大写 P + 三根数据柱，呼应“论文 + 统计图表”。
输出多尺寸 ico 供窗口标题、任务栏与 Inno Setup 安装包共用。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "paperlab" / "resources" / "app.ico"
SRC = Path(__file__).resolve().parent.parent / "paperlab" / "resources" / "app_256.png"
SIZE = 256
BG = (31, 78, 121, 255)      # 与“中文期刊”主题主色 #1f4e79 一致
WHITE = (255, 255, 255, 255)
ACCENT = (192, 0, 0, 255)    # 主题第二色 #c00000


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_icon() -> Path:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, SIZE - 8, SIZE - 8], radius=44, fill=BG)

    # 大写 P，偏左上，给右下角的数据柱留位
    font = _font(150)
    d.text((34, 26), "P", font=font, fill=WHITE)

    # 三根数据柱（白/白/强调红），右下角
    bars = [(150, 168, WHITE), (180, 140, WHITE), (210, 116, ACCENT)]
    base = 224
    width = 20
    for x, top, color in bars:
        d.rounded_rectangle([x, top, x + width, base], radius=4, fill=color)
    d.rectangle([144, base, 236, base + 8], fill=WHITE)

    SRC.parent.mkdir(parents=True, exist_ok=True)
    img.save(SRC)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
             (128, 128), (256, 256)]
    img.save(OUT, format="ICO", sizes=sizes)
    return OUT


if __name__ == "__main__":
    path = build_icon()
    print(f"图标已生成：{path}")
