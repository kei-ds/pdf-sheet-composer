"""Single-page cover editor with a live PDF preview."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pymupdf as pdf

from .cover import FONTS, Cover, draw_cover, place


class CoverEditor(tk.Toplevel):
    def __init__(self, ui, cover, width, height):
        super().__init__(ui.root, bg="white")
        self.title("制作封面")
        self.transient(ui.root)
        self.resizable(False, False)
        self.result = None
        self.timer = None
        self.width_pt, self.height_pt = width, height
        p = ui.p
        self.p = p
        w, h = p(920), p(556)
        x = ui.root.winfo_rootx() + (ui.root.winfo_width() - w) // 2
        y = ui.root.winfo_rooty() + (ui.root.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        data = cover or Cover(font="微软雅黑" if "微软雅黑" in FONTS else FONTS[0])
        self.family = tk.StringVar(self, value=data.font)
        self.size = tk.StringVar(self, value=str(data.size))
        self.bold = tk.BooleanVar(self, value=data.bold)
        self.image, self.image_name = data.image, data.image_name
        self.positions = {"image": data.image_pos, "text": data.text_pos}
        self.image_scale = tk.IntVar(self, value=round(data.image_scale * 100))
        self.snap = tk.BooleanVar(self, value=True)
        self.selected = "text" if data.text else "image"
        self.drag = None
        self.items = {}
        self.canvas = tk.Canvas(self, width=p(464), bg="#e6edf2", highlightthickness=0)
        self.canvas.pack(side="right", fill="y", padx=p(15), pady=p(15))
        self.canvas.bind("<ButtonPress-1>", self.begin_drag)
        self.canvas.bind("<B1-Motion>", self.move_drag)
        self.canvas.bind("<ButtonRelease-1>", self.end_drag)
        self.canvas.bind("<Motion>", self.hover)
        panel = tk.Frame(self, bg="white")
        panel.pack(fill="both", expand=True, padx=(p(20), 0), pady=p(18))
        ui.label(panel, "封面文字", 16, bold=True).pack(anchor="w")
        self.text = tk.Text(
            panel,
            height=4,
            width=1,
            font=ui.font(15),
            wrap="char",
            relief="solid",
            borderwidth=1,
            padx=p(8),
            pady=p(6),
            undo=True,
        )
        self.text.pack(fill="x", pady=p(9))
        self.text.insert("1.0", data.text)
        bar = tk.Frame(panel, bg="white")
        bar.pack(fill="x")
        ttk.Combobox(
            bar, values=FONTS, textvariable=self.family, state="readonly", width=12, font=ui.font()
        ).pack(side="left")
        ui.label(bar, "字号").pack(side="left", padx=p(8))
        tk.Spinbox(bar, from_=8, to=120, width=4, textvariable=self.size, font=ui.font()).pack(
            side="left"
        )
        tk.Checkbutton(
            bar,
            text="加粗",
            variable=self.bold,
            bg="white",
            activebackground="white",
            font=ui.font(),
        ).pack(side="left", padx=p(6))

        def button(parent, text, fn, main=False):
            return tk.Button(
                parent,
                text=text,
                command=fn,
                relief="flat",
                borderwidth=0,
                font=ui.font(13, True),
                cursor="hand2",
                padx=p(14),
                pady=p(7),
                bg="#00766d" if main else "#eff4f7",
                fg="white" if main else "#142e40",
            )

        row = tk.Frame(panel, bg="white")
        row.pack(fill="x", pady=(p(18), p(6)))
        button(row, "插入图片", self.choose).pack(side="left")
        button(row, "移除图片", self.clear).pack(side="left", padx=p(9))
        self.filename = ui.label(panel, "", 12, "#536d7e")
        self.filename.pack(fill="x")
        scale_bar = tk.Frame(panel, bg="white")
        scale_bar.pack(fill="x", pady=p(6))
        ui.label(scale_bar, "图片大小").pack(side="left")
        self.percent = ui.label(scale_bar, "100%", 12)
        self.percent.pack(side="right")
        self.slider = tk.Scale(
            scale_bar,
            from_=10,
            to=100,
            orient="horizontal",
            showvalue=False,
            variable=self.image_scale,
            highlightthickness=0,
            bg="white",
            troughcolor="#d9e7e9",
            sliderlength=p(20),
            width=p(12),
            bd=0,
        )
        self.slider.pack(side="left", fill="x", expand=True, padx=p(8))
        align = tk.Frame(panel, bg="white")
        align.pack(fill="x", pady=p(6))
        ui.label(align, "对齐对象").pack(side="left", padx=(0, p(6)))
        self.target = tk.StringVar(value="文字" if self.selected == "text" else "图片")
        selector = ttk.Combobox(
            align,
            values=["文字", "图片"],
            textvariable=self.target,
            state="readonly",
            font=ui.font(),
            width=6,
        )
        selector.pack(side="left")
        selector.bind(
            "<<ComboboxSelected>>",
            lambda _: self.select("text" if self.target.get() == "文字" else "image"),
        )
        tk.Checkbutton(
            align,
            text="自动吸附中线",
            variable=self.snap,
            font=ui.font(),
            bg="white",
            activebackground="white",
        ).pack(side="right")
        tools = tk.Frame(panel, bg="white")
        tools.pack(fill="x", pady=p(4))
        button(tools, "水平居中", lambda: self.center(0)).pack(side="left")
        button(tools, "垂直居中", lambda: self.center(1)).pack(side="left", padx=p(6))
        button(tools, "自动排版", self.reset_positions).pack(side="left")
        actions = tk.Frame(panel, bg="white")
        actions.pack(side="bottom", fill="x")
        button(actions, "应用封面", self.save, True).pack(side="right")
        button(actions, "取消", self.destroy).pack(side="right", padx=p(10))
        ui.label(
            panel,
            "在右侧拖动文字或图片。自动排版会将两者上下排列，\n整体居中。辅助线不会打印。",
            12,
            "#536d7e",
            justify="left",
        ).pack(anchor="w", pady=p(12))
        for var in (self.family, self.size, self.bold, self.image_scale):
            var.trace_add("write", self.schedule)
        self.text.bind("<<Modified>>", self.changed)
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()
        self.text.focus_set()
        self.schedule()

    def destroy(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        super().destroy()

    def changed(self, event):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self.schedule()

    def choose(self):
        path = filedialog.askopenfilename(
            parent=self, title="插入封面图片", filetypes=[("图片", "*.png *.jpg *.jpeg")]
        )
        if not path:
            return
        try:
            data = Path(path).read_bytes()
            pdf.Pixmap(data)
        except (OSError, ValueError, RuntimeError):
            messagebox.showerror("图片无法打开", "请选用有效的 PNG 或 JPEG 图片。", parent=self)
            return
        self.image, self.image_name = data, Path(path).name
        self.selected = "image"
        self.schedule()

    def clear(self):
        self.image, self.image_name = b"", ""
        self.positions["image"] = None
        self.selected = "text"
        self.schedule()

    def hit(self, event):
        for key in ("text", "image"):
            if key in self.items:
                rect = self.items[key][1]
                if (
                    pdf.Point((event.x - self.x0) / self.zoom, (event.y - self.y0) / self.zoom)
                    in rect
                ):
                    return key
        return None

    def hover(self, event):
        self.canvas.config(cursor="fleur" if self.hit(event) else "")

    def select(self, key):
        self.selected = key
        self.target.set("文字" if key == "text" else "图片")
        self.canvas.delete("outline")
        if key in self.items:
            r = self.items[key][1]
            self.canvas.create_rectangle(
                self.x0 + r.x0 * self.zoom,
                self.y0 + r.y0 * self.zoom,
                self.x0 + r.x1 * self.zoom,
                self.y0 + r.y1 * self.zoom,
                outline="#00897b",
                dash=(5, 3),
                width=self.p(1),
                tags="outline",
            )

    def begin_drag(self, event):
        if self.timer:
            self.after_cancel(self.timer)
            self.render()
        key = self.hit(event)
        if key:
            self.select(key)
            self.drag = (event.x, event.y, self.items[key][1])

    def move_drag(self, event):
        if not self.drag:
            return
        x, y, r = self.drag
        w, h = self.width_pt, self.height_pt
        cx = (r.x0 + r.x1) / 2 + (event.x - x) / self.zoom
        cy = (r.y0 + r.y1) / 2 + (event.y - y) / self.zoom
        self.canvas.delete("guide")
        if self.snap.get():
            line = {"fill": "#00897b", "dash": (4, 3), "width": self.p(1), "tags": "guide"}
            if abs(cx - w / 2) * self.zoom <= self.p(6):
                cx = w / 2
                sx = self.x0 + cx * self.zoom
                self.canvas.create_line(sx, self.y0, sx, self.y0 + h * self.zoom, **line)
            if abs(cy - h / 2) * self.zoom <= self.p(6):
                cy = h / 2
                sy = self.y0 + cy * self.zoom
                self.canvas.create_line(self.x0, sy, self.x0 + w * self.zoom, sy, **line)
        self.position((cx / w, cy / h))

    def end_drag(self, event):
        self.drag = None
        self.canvas.delete("guide")

    def position(self, center):
        item, old = self.items[self.selected]
        w, h = self.width_pt, self.height_pt
        rect = place(w, h, old.width, old.height, center)
        self.canvas.move(item, (rect.x0 - old.x0) * self.zoom, (rect.y0 - old.y0) * self.zoom)
        self.items[self.selected] = (item, rect)
        self.positions[self.selected] = (
            (rect.x0 + rect.x1) / (2 * w),
            (rect.y0 + rect.y1) / (2 * h),
        )
        self.select(self.selected)

    def center(self, axis):
        if self.timer:
            self.after_cancel(self.timer)
            self.render()
        if self.selected in self.items:
            r = self.items[self.selected][1]
            center = [(r.x0 + r.x1) / (2 * self.width_pt), (r.y0 + r.y1) / (2 * self.height_pt)]
            center[axis] = 0.5
            self.position(center)

    def reset_positions(self):
        self.positions = {"text": None, "image": None}
        self.schedule()

    def schedule(self, *args):
        self.percent.config(text=f"{self.image_scale.get()}%")
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(200, self.render)

    def render(self):
        self.timer = None
        self.drag = None
        self.items.clear()
        self.photos = {}
        self.canvas.delete("all")
        self.slider.config(state="normal" if self.image else "disabled")
        self.filename.configure(text=self.image_name or "可选 PNG 或 JPEG 图片")
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        try:
            if not self.size.get().isdigit() or not 8 <= int(self.size.get()) <= 120:
                raise ValueError("字号范围为 8 到 120 磅")
            cover = Cover(
                self.text.get("1.0", "end-1c").strip(),
                self.family.get(),
                int(self.size.get()),
                self.bold.get(),
                self.image,
                self.image_name,
                text_pos=self.positions["text"],
                image_pos=self.positions["image"],
                image_scale=self.image_scale.get() / 100,
            )
            with pdf.open() as doc:
                layers = {}
                draw_cover(doc, self.width_pt, self.height_pt, cover, layers=layers)
                z = self.zoom = min(
                    (w - self.p(28)) / self.width_pt, (h - self.p(28)) / self.height_pt
                )
                self.x0 = (w - self.width_pt * z) / 2
                self.y0 = (h - self.height_pt * z) / 2
                self.canvas.create_rectangle(
                    self.x0, self.y0, w - self.x0, h - self.y0, fill="white", outline="#acbfca"
                )
                for key, (index, rect) in layers.items():
                    clip = rect + (-2, -2, 2, 2)
                    pix = doc[index].get_pixmap(matrix=pdf.Matrix(z, z), clip=clip, alpha=True)
                    self.photos[key] = tk.PhotoImage(data=pix.tobytes("png"), format="PNG")
                    item = self.canvas.create_image(
                        self.x0 + pix.x, self.y0 + pix.y, anchor="nw", image=self.photos[key]
                    )
                    self.items[key] = (item, rect)
            self.select(self.selected if self.selected in self.items else next(iter(self.items)))
            return cover
        except Exception as exc:  # noqa: BLE001 - show invalid cover settings in the preview
            self.canvas.create_text(
                w / 2,
                h / 2,
                text=str(exc),
                font=("Microsoft YaHei UI", -self.p(14)),
                fill="#536d7e",
                width=w - self.p(32),
            )
            return None

    def save(self):
        if self.timer:
            self.after_cancel(self.timer)
        self.result = self.render()
        if self.result:
            self.destroy()
