"""N-up PDF imposition. The preview and the writer share one layout."""

import os
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path, PureWindowsPath

import pymupdf as pdf

from . import APP_NAME
from .contents import draw_contents, paginate
from .cover import Cover, draw_cover

# Keep physical dimensions in millimetres until the PDF boundary. The library's
# named sizes round each edge to an integer point before layout.
PAPER_MM = {"A4": (210, 297), "A3": (297, 420), "Letter": (215.9, 279.4)}
PT_PER_MM = 72 / 25.4

GRIDS = {
    2: ((1, 2), (2, 1)),
    3: ((1, 3), (3, 1)),
    4: ((2, 2), (1, 4), (4, 1)),
    6: ((2, 3), (3, 2)),
    8: ((2, 4), (4, 2)),
    9: ((3, 3),),
    12: ((3, 4), (4, 3)),
    16: ((4, 4),),
}


def grid_options(n):
    return {f"{cols} 列 × {rows} 行": (cols, rows) for cols, rows in GRIDS[n]}


@dataclass(frozen=True)
class Source:
    path: Path
    count: int
    landscape: int
    stamp: tuple
    aspect: float


@dataclass(frozen=True)
class Tile:
    src: Source
    index: int
    number: int


@dataclass(frozen=True)
class Job:
    name: str
    sheets: list
    width: float
    height: float
    columns: int
    rows: int
    contents: tuple = ()
    footer: bool = False
    skip_contents: bool = False
    cover: Cover | None = None

    @property
    def cover_count(self):
        return int(self.cover is not None)

    @property
    def body_start(self):
        return self.cover_count + len(self.contents)

    @property
    def number_start(self):
        return self.body_start if self.skip_contents else self.cover_count

    @property
    def numbered_count(self):
        return self.page_count - self.number_start

    @property
    def page_count(self):
        return self.body_start + len(self.sheets)


def named_jobs(jobs, name):
    """Validate a filename without letting it change the output directory."""
    stem = name.strip()
    if not stem:
        return jobs
    if stem.lower().endswith(".pdf"):
        stem = stem[:-4].strip()
    if (
        not stem
        or stem.endswith(".")
        or PureWindowsPath(stem).is_reserved()
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', stem)
    ):
        raise ValueError("请输入有效的文件名，不要包含路径或特殊符号。")
    if len(stem.encode("utf-16-le")) > 460:
        raise ValueError("文件名过长，请缩短后再导出。")
    return [
        replace(job, name=(stem if len(jobs) == 1 else f"{stem}_{i:02}") + ".pdf")
        for i, job in enumerate(jobs, 1)
    ]


def sort_key(path):
    return [int(s) if s.isdigit() else s.casefold() for s in re.split(r"(\d+)", Path(path).name)]


def stamp(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def inspect_pdf(path):
    path = Path(path).resolve()
    signature = stamp(path)
    with pdf.open(path) as doc:
        if not doc.is_pdf:
            raise ValueError("文件格式不是 PDF")
        if doc.needs_pass:
            raise ValueError("请先解除打开密码")
        if not len(doc):
            raise ValueError("文件没有页面")
        ratios = [box.width / box.height for box in (p.rect for p in doc)]
        return Source(
            path, len(doc), sum(r >= 1 for r in ratios), signature, sum(ratios) / len(ratios)
        )


def geometry(sources, paper, n, layout, direction):
    """Keep six/eight-up handouts consistent, otherwise maximise picture area."""
    w, h = (edge * PT_PER_MM for edge in PAPER_MM[paper])
    sizes = {"竖向": [(w, h)], "横向": [(h, w)], "自动": [(w, h), (h, w)]}
    total = sum(s.count for s in sources)
    aspect = sum(s.aspect * s.count for s in sources) / total if total else 16 / 9
    if n in (6, 8) and direction == "自动":
        # Both handout presets use a portrait sheet for landscape slides.
        # Avoid rotating the sheet merely because a slide crosses a ratio threshold.
        wide = sum(s.landscape for s in sources) * 2 >= total
        cols, rows = GRIDS[n][0 if wide else 1] if layout == "自动" else grid_options(n)[layout]
        return (w, h, cols, rows) if cols < rows else (h, w, cols, rows)
    choices = GRIDS[n] if layout == "自动" else [grid_options(n)[layout]]
    if n == 4 and layout == "自动":
        choices = [(2, 2)]

    def score(candidate):
        width, height, cols, rows = candidate
        cw, ch, _, _, band = cell_size(width, height, cols, rows)
        return min(cw / aspect, ch - band)

    return max(((pw, ph, c, r) for pw, ph in sizes[direction] for c, r in choices), key=score)


def cell_size(width, height, cols, rows, footer=False):
    unit = min(width, height) / 595
    margin, gap, band = 15 * unit, 9 * unit, 14 * unit
    cw = (width - margin * 2 - gap * (cols - 1)) / cols
    reserve = 24 * unit if footer else 0
    ch = (height - reserve - margin * 2 - gap * (rows - 1)) / rows
    return cw, ch, margin, gap, band


def plan(
    sources,
    paper="A4",
    layout="自动",
    separate=False,
    fresh=False,
    restart=False,
    *,
    n=8,
    direction="自动",
    contents=False,
    footer=False,
    skip_contents=False,
    cover=None,
):
    if not sources:
        return []
    if separate:
        return [
            plan(
                [source],
                paper,
                layout,
                n=n,
                direction=direction,
                contents=contents,
                footer=footer,
                skip_contents=skip_contents,
                cover=cover,
            )[0]
            for source in sources
        ]
    w, h, columns, rows = geometry(sources, paper, n, layout, direction)
    sheets = []
    number = 0
    for src in sources:
        if restart:
            number = 0
        for index in range(src.count):
            if not sheets or len(sheets[-1]) == n or (index == 0 and fresh):
                sheets.append([])
            number += 1
            sheets[-1].append(Tile(src, index, number))
    name = sources[0].path.stem if len(sources) == 1 else "合并"
    suffix = f"_{n}合1.pdf"
    index_pages = paginate(sheets, w, h) if contents else ()
    return [
        Job(
            name[:130] + suffix,
            sheets,
            w,
            h,
            columns,
            rows,
            index_pages,
            footer,
            skip_contents,
            cover,
        )
    ]


class Reader:
    """Keep only the current source open, including at sheet boundaries."""

    def __init__(self):
        self.src = self.doc = None

    def get(self, src):
        if self.src != src:
            self.close()
            if stamp(src.path) != src.stamp:
                raise ValueError(f"{src.path.name} 已更改，请重新添加")
            self.doc = pdf.open(src.path)
            if self.doc.has_annots() or self.doc.is_form_pdf:
                self.doc.bake(annots=True, widgets=True)
            self.src = src
        return self.doc

    def close(self):
        if self.doc is not None:
            self.doc.close()
        self.doc = self.src = None


def draw_sheet(output, reader, job, tiles):
    page = output.new_page(width=job.width, height=job.height)
    cols, rows = job.columns, job.rows
    unit = min(job.width, job.height) / 595
    cw, ch, margin, gap, band = cell_size(job.width, job.height, cols, rows, job.footer)
    for pos, tile in enumerate(tiles):
        x = margin + pos % cols * (cw + gap)
        y = margin + pos // cols * (ch + gap)
        doc = reader.get(tile.src)
        source = doc[tile.index]
        if source.rotation:
            source.remove_rotation()
        box = source.rect
        ratio = min(cw / box.width, (ch - band) / box.height)
        w, h = box.width * ratio, box.height * ratio
        left, top = x + (cw - w) / 2, y + (ch - band - h) / 2
        dest = pdf.Rect(left, top, left + w, top + h)
        if source.get_contents():
            page.show_pdf_page(dest, doc, tile.index)
        page.draw_rect(dest, color=(0.74, 0.78, 0.82), width=0.4 * unit)
        # Keep the number outside the original content, even for full-bleed scans.
        label = str(tile.number)
        size = 9.5 * unit
        tw = pdf.get_text_length(label, fontname="hebo", fontsize=size)
        cx, cy = x + cw / 2, dest.y1 + 8 * unit
        for side in [-1, 1]:
            start = cx + side * (tw / 2 + 5 * unit)
            page.draw_line(
                (start, cy),
                (start + side * 15 * unit, cy),
                width=0.55 * unit,
                color=(0.63, 0.68, 0.74),
            )
        page.insert_text(
            (cx - tw / 2, cy + 3.3 * unit),
            label,
            fontsize=size,
            fontname="hebo",
            color=(0.09, 0.17, 0.25),
        )
    return page


def draw_footer(page, job, index):
    if not job.footer or index < job.number_start:
        return
    # A preview document has just one page, so use the final output index.
    label = f"{index + 1 - job.number_start} / {job.numbered_count}"
    unit = min(job.width, job.height) / 595
    size = 12 * unit
    width = pdf.get_text_length(label, fontname="hebo", fontsize=size)
    page.insert_text(
        ((job.width - width) / 2, job.height - 19 * unit),
        label,
        fontname="hebo",
        fontsize=size,
        color=(0.08, 0.17, 0.24),
    )


def preview(job, sheet, width, height):
    reader = Reader()
    try:
        with pdf.open() as doc:
            if sheet < job.cover_count:
                page = draw_cover(doc, job.width, job.height, job.cover)
            elif sheet < job.body_start:
                page = doc.new_page(width=job.width, height=job.height)
                draw_contents(page, job, sheet - job.cover_count, links=False)
            else:
                page = draw_sheet(doc, reader, job, job.sheets[sheet - job.body_start])
            draw_footer(page, job, sheet)
            scale = min(width / job.width, height / job.height)
            return page.get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=False).tobytes("ppm")
    finally:
        reader.close()


def export(job, folder, progress=lambda n: None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    reader = Reader()
    toc = []
    with tempfile.NamedTemporaryFile(
        dir=folder, prefix=".pdf-sheet-composer-", suffix=".tmp", delete=False
    ) as f:
        temp = Path(f.name)
    try:
        with pdf.open() as doc:
            if job.cover:
                draw_cover(doc, job.width, job.height, job.cover)
                toc.append([1, "封面", 1])
                progress(1)
            if job.contents:
                toc.append([1, "目录", 1 + job.cover_count])
                for _ in job.contents:
                    doc.new_page(width=job.width, height=job.height)
            for i, tiles in enumerate(job.sheets, 1 + job.body_start):
                for tile in tiles:
                    if tile.index == 0:
                        toc.append([1, tile.src.path.stem, i])
                page = draw_sheet(doc, reader, job, tiles)
                draw_footer(page, job, i - 1)
                progress(i - len(job.contents))
            # Link targets must already exist before inserting PDF destinations.
            for i in range(len(job.contents)):
                pos = i + job.cover_count
                draw_contents(doc[pos], job, i)
                draw_footer(doc[pos], job, pos)
                progress(len(job.sheets) + pos + 1)
            if job.number_start:
                labels = []
                if job.cover:
                    labels.append({"startpage": 0, "prefix": "Cover"})
                if job.skip_contents and job.contents:
                    labels.append({"startpage": job.cover_count, "style": "r", "firstpagenum": 1})
                labels.append({"startpage": job.number_start, "style": "D", "firstpagenum": 1})
                doc.set_page_labels(labels)
            doc.set_toc(toc)
            doc.set_metadata({"title": Path(job.name).stem, "creator": APP_NAME})
            doc.save(temp, garbage=3, deflate=True, use_objstms=1)
        with pdf.open(temp) as check:
            if check.page_count != job.page_count or check.is_repaired:
                raise ValueError("输出文件校验失败")
        # Windows rename fails if a target already exists. Never replace an input.
        for suffix in range(1, 100000):
            dest = folder / (job.name if suffix == 1 else f"{Path(job.name).stem} ({suffix}).pdf")
            if dest.exists():
                continue
            try:
                if os.name == "nt":
                    temp.rename(dest)
                else:
                    os.link(temp, dest)
                return dest
            except FileExistsError:
                continue
        raise FileExistsError("文件名冲突，请换一个输出文件夹")
    finally:
        reader.close()
        temp.unlink(missing_ok=True)
