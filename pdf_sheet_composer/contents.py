"""Printable contents pages. Ranges are inclusive and one-based."""

from dataclasses import dataclass

import pymupdf as pdf

INK = (0.08, 0.17, 0.24)
TEAL = (0, 0.42, 0.39)
MUTED = (0.28, 0.39, 0.46)


@dataclass(frozen=True)
class Entry:
    order: int
    lines: tuple[str, ...]
    start: int
    end: int
    numbers: str

    @property
    def height(self):
        return 30 + 15 * (len(self.lines) - 1)


def span(first, last):
    return str(first) if first == last else f"{first}–{last}"


def wrap_name(name, font, width):
    lines = []
    start = 0
    used = 0
    for i, char in enumerate(name):
        advance = font.text_length(char, fontsize=11)
        if used + advance > width:
            lines.append(name[start:i])
            start, used = i, 0
        used += advance
    return tuple(lines + [name[start:]])


def paginate(sheets, width, height):
    font = pdf.Font("cjk")
    pages = [[]]
    y = 111
    order = 0
    for index, tiles in enumerate(sheets, 1):
        for tile in tiles:
            if tile.index == 0:
                start = index
                first = tile.number
            if tile.index + 1 != tile.src.count:
                continue
            order += 1
            lines = wrap_name(tile.src.path.name, font, width - 330)
            entry = Entry(order, lines, start, index, span(first, tile.number))
            if y + entry.height > height - 48:
                pages.append([])
                y = 111
            pages[-1].append(entry)
            y += entry.height
    return tuple(tuple(page) for page in pages)


def draw_contents(page, job, index, links=True):
    w, h = job.width, job.height
    count = len(job.contents)
    offset = job.body_start - job.number_start
    font = pdf.Font("cjk")
    writers = {color: pdf.TextWriter(page.rect) for color in (INK, MUTED, TEAL)}

    def label(x, y, text, size=11, color=INK, right=False):
        if right:
            x -= font.text_length(text, fontsize=size)
        writers[color].append((x, y), text, font=font, fontsize=size)

    page.draw_rect((32, 35, 37, 61), color=None, fill=TEAL)
    label(49, 57, "目录", 24)
    total = job.contents[-1][-1].order
    prefix = "正文" if job.skip_contents else "共"
    label(w - 32, 55, f"{total} 份文件    /    {prefix} {job.numbered_count} 页", 11, MUTED, True)
    page.draw_rect((32, 82, w - 32, 111), color=None, fill=(0.90, 0.96, 0.95))
    label(41, 101, "序号", 10, TEAL)
    label(82, 101, "文件名", 10, TEAL)
    label(w - 153, 101, "原页编号", 10, TEAL, True)
    label(w - 42, 101, "拼接后页码", 10, TEAL, True)
    y = 111
    for entry in job.contents[index]:
        label(41, y + 19, f"{entry.order:02}", 10, MUTED)
        for i, line in enumerate(entry.lines):
            label(82, y + 19 + 15 * i, line)
        label(w - 153, y + 19, entry.numbers, 10, MUTED, True)
        label(w - 42, y + 19, span(entry.start + offset, entry.end + offset), 11, TEAL, True)
        bottom = y + entry.height
        page.draw_line((32, bottom), (w - 32, bottom), color=(0.83, 0.88, 0.90), width=0.6)
        if links:
            page.insert_link(
                {
                    "kind": pdf.LINK_GOTO,
                    "from": pdf.Rect(32, y, w - 32, bottom),
                    "page": entry.start + job.body_start - 1,
                    "to": pdf.Point(0, 0),
                }
            )
        y = bottom
    label(32, h - 23, "点击文件名跳转至起始页", 9, MUTED)
    if not job.footer and not job.skip_contents:
        label(w - 32, h - 23, f"目录    {index + 1} / {count}", 9, MUTED, True)
    for color, writer in writers.items():
        writer.write_text(page, color=color)
