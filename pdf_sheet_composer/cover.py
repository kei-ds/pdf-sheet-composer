"""Cover layout shared by the editor, print preview and PDF writer."""

import os
from dataclasses import dataclass
from pathlib import Path

import pymupdf as pdf

FONTS_DIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
FONT_FILES = {
    "微软雅黑": "msyh.ttc",
    "宋体": "simsun.ttc",
    "黑体": "simhei.ttf",
    "楷体": "simkai.ttf",
    "仿宋": "simfang.ttf",
    "Arial": "arial.ttf",
    "Times New Roman": "times.ttf",
}
FONTS = ["默认中文"] + [name for name, f in FONT_FILES.items() if (FONTS_DIR / f).is_file()]


@dataclass(frozen=True)
class Cover:
    text: str = ""
    font: str = "默认中文"
    size: int = 36
    bold: bool = False
    image: bytes = b""
    image_name: str = ""
    text_pos: tuple[float, float] | None = None
    image_pos: tuple[float, float] | None = None
    image_scale: float = 1.0


def place(width, height, w, h, center):
    """Clamp relative centre coordinates, leaving a small printable margin."""
    margin = min(width, height) * 0.03
    x = max(margin, min(width - margin - w, center[0] * width - w / 2))
    y = max(margin, min(height - margin - h, center[1] * height - h / 2))
    return pdf.Rect(x, y, x + w, y + h)


def wrap(text, font, size, available):
    lines = []
    for paragraph in text.expandtabs(4).split("\n"):
        line, width = "", 0
        for char in paragraph:
            advance = font.text_length(char, fontsize=size)
            if width + advance > available and line:
                lines.append(line)
                line, width = "", 0
            line += char
            width += advance
        lines.append(line)
    return lines


def draw_cover(doc, width, height, cover, *, layers=None):
    if not cover.text.strip() and not cover.image:
        raise ValueError("请填写封面文字或插入图片")
    page = doc.new_page(width=width, height=height)
    pad = min(width, height) * 0.08
    usable = width - 2 * pad
    gap = pad * 0.75 if cover.text.strip() and cover.image else 0
    text_height = 0
    if cover.text.strip():
        if not 8 <= cover.size <= 120:
            raise ValueError("字号范围为 8 到 120 磅")
        filename = FONT_FILES.get(cover.font)
        font = pdf.Font(fontfile=str(FONTS_DIR / filename)) if filename else pdf.Font("cjk")
        limit = (height - 2 * pad) * (0.50 if cover.image else 1)
        size = cover.size
        while size >= 8:
            lines = wrap(cover.text.strip(), font, size, usable)
            text_height = 1.4 * size * len(lines)
            if text_height <= limit:
                break
            size -= 1
        else:
            raise ValueError("文字过长，请减少文字或换行数量")
    image_height = 0
    if cover.image:
        image = pdf.Pixmap(cover.image)
        image_height = cover.image_scale * min(
            usable * image.height / image.width, height - 2 * pad - text_height - gap
        )
        image_width = image_height * image.width / image.height
        del image
    y = (height - text_height - gap - image_height) / 2
    # Render each object on a separate transparent page for smooth canvas dragging.
    if cover.image:
        center = cover.image_pos or (0.5, (y + text_height + gap + image_height / 2) / height)
        bounds = place(width, height, image_width, image_height, center)
        page.insert_image(bounds, stream=cover.image)
        if layers is not None:
            layers["image"] = (page.number, bounds)
    if text_height:
        if layers is not None and cover.image:
            page = doc.new_page(width=width, height=height)
        center = cover.text_pos or (0.5, (y + text_height / 2) / height)
        text_width = max(font.text_length(line, fontsize=size) for line in lines)
        bounds = place(width, height, text_width, text_height, center)
        y = bounds.y0
        writer = pdf.TextWriter(page.rect)
        for line in lines:
            x = bounds.x0 + (text_width - font.text_length(line, fontsize=size)) / 2
            if line:
                writer.append((x, y + size * 1.06), line, font=font, fontsize=size)
            y += 1.4 * size
        writer.write_text(page, color=(0.07, 0.15, 0.23), render_mode=2 if cover.bold else 0)
        if layers is not None:
            layers["text"] = (page.number, bounds)
        else:
            # Only the cover exists at this point. Leave imported PDF fonts untouched.
            doc.subset_fonts()
    return page
