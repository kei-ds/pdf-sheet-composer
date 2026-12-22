"""Windows desktop interface for PDF preview and batch export."""

import ctypes
import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

from . import APP_NAME
from .cover_editor import CoverEditor
from .impose import (
    GRIDS,
    PAPER_MM,
    PT_PER_MM,
    export,
    geometry,
    grid_options,
    inspect_pdf,
    named_jobs,
    plan,
    preview,
    sort_key,
)

INK, MUTED, EDGE = "#142e40", "#536d7e", "#dbe4ea"
BASE, WHITE, PALE = "#f0f4f7", "#ffffff", "#e4f4f1"
TEAL, DARK = "#00766d", "#005950"
ALL, EACH = "合并为一个 PDF", "每份单独导出"
AUTO = "自动"


class Window:
    def __init__(self, root):
        self.root = root
        root.title(f"{APP_NAME}  ·  PDF 多布局拼版与编号")
        root.configure(bg=BASE)
        icon = Path(__file__).parent / "assets" / "app.ico"
        if icon.exists():
            root.iconbitmap(str(icon))
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        self.scale = min(root.winfo_fpixels("1i") / 96, sw / 1000, (sh - 70) / 672)
        p = self.p
        width, height = min(p(1040), sw - 24), min(p(744), sh - p(86))
        root.geometry(f"{width}x{height}+{(sw - width) // 2}+{max(0, (sh - height) // 2 - p(25))}")
        root.minsize(p(900), p(610))
        root.option_add("*TCombobox*Listbox.font", self.font(13))
        self.sources, self.jobs, self.sheets = [], [], []
        self.busy = False
        self.folder = None
        self.last_result = None
        self.image = self.timer = None
        self.index = 0
        self.events = Queue()
        self.mode, self.layout, self.paper = (
            tk.StringVar(value=ALL),
            tk.StringVar(value=AUTO),
            tk.StringVar(value="A4"),
        )
        self.n, self.direction = 8, tk.StringVar(value=AUTO)
        self.fresh, self.restart = tk.BooleanVar(), tk.BooleanVar()
        self.contents = tk.BooleanVar(value=False)
        self.footer_enabled = tk.BooleanVar(value=False)
        self.skip_contents = tk.BooleanVar()
        self.cover_enabled = tk.BooleanVar()
        self.cover = None
        self.controls, self.combos, self.checks = [], [], []
        self.style()
        self.header()
        self.footer()
        body = tk.Frame(root, bg=BASE)
        body.pack(fill="both", expand=True, padx=p(20), pady=p(16))
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=57, uniform="area")
        body.columnconfigure(1, weight=43, uniform="area")
        left = tk.Frame(body, bg=BASE)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, p(14)))
        self.options(left)
        self.queue(left)
        self.viewer(body)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-o>", lambda _: self.add_files())
        root.bind("<Control-O>", lambda _: self.add_files())
        root.bind("<Prior>", lambda _: self.turn(-1))
        root.bind("<Next>", lambda _: self.turn(1))
        if hasattr(root, "drop_target_register"):
            root.drop_target_register(DND_FILES)
            root.dnd_bind("<<Drop>>", lambda e: self.add(root.tk.splitlist(e.data)))
        else:
            self.tip.config(text="点击这里选择 PDF 或使用上方按钮")
        self.refresh()

    def p(self, value):
        return max(1, round(self.scale * value))

    def font(self, size=13, bold=False):
        return ("Microsoft YaHei UI", -self.p(size), "bold" if bold else "normal")

    def style(self):
        p = self.p
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(
            "Treeview",
            background=WHITE,
            fieldbackground=WHITE,
            foreground=INK,
            font=self.font(),
            rowheight=p(32),
            borderwidth=0,
            relief="flat",
        )
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.map("Treeview", background=[("selected", PALE)], foreground=[("selected", DARK)])
        s.configure(
            "Treeview.Heading",
            font=self.font(12),
            foreground=MUTED,
            background="#f3f7fa",
            padding=(p(3), p(5)),
            borderwidth=0,
            relief="flat",
        )
        s.map("Treeview.Heading", background=[("active", "#f3f7fa")])
        s.configure(
            "TCombobox",
            padding=(p(7), p(5)),
            bordercolor=EDGE,
            arrowsize=p(14),
            lightcolor=WHITE,
            darkcolor=WHITE,
            arrowcolor=MUTED,
        )
        # Clam normally paints focused readonly text white on a dark field.
        # Override both colours together, including after selection_clear().
        s.map(
            "TCombobox",
            foreground=[("disabled", MUTED), ("readonly", INK)],
            fieldbackground=[("readonly", WHITE)],
            selectbackground=[("readonly", WHITE)],
            selectforeground=[("readonly", INK)],
            bordercolor=[("focus", TEAL)],
        )
        s.configure(
            "Vertical.TScrollbar",
            arrowsize=p(12),
            background=EDGE,
            troughcolor=WHITE,
            bordercolor=WHITE,
            lightcolor=WHITE,
            darkcolor=WHITE,
            arrowcolor=MUTED,
        )
        s.configure(
            "Horizontal.TProgressbar",
            background=TEAL,
            troughcolor=BASE,
            borderwidth=0,
            lightcolor=TEAL,
            darkcolor=TEAL,
            thickness=p(4),
        )

    def panel(self, parent):
        return tk.Frame(parent, bg=WHITE, highlightthickness=1, highlightbackground=EDGE)

    def label(self, parent, text, size=13, color=INK, bold=False, **kw):
        return tk.Label(
            parent,
            text=text,
            font=self.font(size, bold),
            fg=color,
            bg=parent["bg"],
            anchor="w",
            bd=0,
            padx=0,
            pady=0,
            **kw,
        )

    def button(self, parent, text, cmd, kind="soft", pad=10, big=False):
        bg, fg, hover = {
            "main": (TEAL, WHITE, DARK),
            "soft": (BASE, INK, "#e0e9ef"),
            "accent": (PALE, TEAL, "#cfede9"),
            "plain": (WHITE, MUTED, BASE),
        }[kind]
        b = tk.Button(
            parent,
            text=text,
            command=cmd,
            takefocus=True,
            font=self.font(15 if big else 13, kind == "main"),
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            disabledforeground="#a1b1bc",
            padx=self.p(pad),
            pady=self.p(9 if big else 5),
            bd=0,
            relief="flat",
            highlightthickness=0,
            cursor="hand2",
        )
        b.bind("<Enter>", lambda _: b.configure(bg=hover) if b["state"] != "disabled" else None)
        b.bind("<Leave>", lambda _: b.configure(bg=bg))
        self.controls.append(b)
        return b

    def header(self):
        p = self.p
        bar = tk.Frame(self.root, bg=WHITE)
        bar.pack(fill="x")
        mark = tk.Canvas(bar, width=p(38), height=p(38), bg=TEAL, highlightthickness=0)
        mark.pack(side="left", padx=(p(21), p(12)), pady=p(13))
        for i in range(8):
            x, y = 7 + i % 2 * 13, 6 + i // 2 * 7
            mark.create_rectangle(
                p(x), p(y), p(x + 11), p(y + 5), fill=WHITE if i < 7 else "#ffbe65", outline=""
            )
        self.label(bar, APP_NAME, 21, INK, True).pack(side="left")
        self.label(bar, "PDF 多布局拼版与编号", 13, MUTED).pack(side="left", padx=p(17))
        self.stats = self.label(bar, "", 14, TEAL, True)
        self.stats.pack(side="right", padx=p(22))

    def footer(self):
        p = self.p
        bar = tk.Frame(self.root, bg=WHITE)
        bar.pack(side="bottom", fill="x")
        self.go = self.button(bar, "导出 PDF", self.start, "main", 36, True)
        self.go.pack(side="right", padx=p(22), pady=p(16))
        self.open_btn = self.button(bar, "打开结果", self.open_result, "accent")
        self.button(bar, "更改目录", self.change_folder).pack(side="right", padx=p(6))
        text = tk.Frame(bar, bg=WHITE)
        text.pack(side="left", fill="x", expand=True, padx=p(22))
        names = tk.Frame(text, bg=WHITE)
        names.pack(fill="x", pady=(p(6), p(3)))
        self.name_label = self.label(names, "文件名", 13, INK, True)
        self.name_label.pack(side="left", padx=(0, p(8)))
        self.output_name = tk.StringVar()
        self.name_input = ttk.Entry(
            names, textvariable=self.output_name, font=self.font(), width=16
        )
        self.name_input.pack(side="left", fill="x", expand=True)
        self.name_hint = self.label(names, ".pdf", 12, MUTED)
        self.name_hint.pack(side="left", padx=p(6))
        self.auto_name = ""
        self.where = self.label(text, "", 13, INK, True)
        self.where.pack(fill="x")
        self.status = self.label(text, "", 12, MUTED)
        self.status.pack(fill="x", pady=(p(4), 0))
        self.progress = ttk.Progressbar(self.root, mode="determinate")

    def choose_count(self, n):
        if self.busy or n == self.n:
            return
        self.n = n
        self.layout.set(AUTO)
        self.grid_menu.configure(values=[AUTO, *grid_options(n)])
        self.refresh()

    def options(self, parent):
        p = self.p
        box = self.panel(parent)
        box.pack(side="bottom", fill="x", pady=(p(13), 0))
        choices = tk.Frame(box, bg=WHITE)
        choices.pack(fill="x", padx=p(14), pady=(p(14), p(10)))
        self.presets = {}
        for i, n in enumerate(GRIDS):
            choices.columnconfigure(i, weight=1, uniform="preset")
            b = tk.Button(
                choices,
                text=f"{n}合1",
                font=self.font(13, True),
                command=lambda count=n: self.choose_count(count),
                relief="flat",
                bd=0,
                padx=0,
                pady=p(7),
                cursor="hand2",
                activebackground=DARK,
                activeforeground=WHITE,
                highlightthickness=0,
            )
            b.grid(row=0, column=i, sticky="ew", padx=p(2))
            self.presets[n] = b
            self.controls.append(b)
        wrap = tk.Frame(box, bg=WHITE)
        wrap.pack(fill="x", padx=p(17), pady=(0, p(12)))
        for i, (title, var, values, weight) in enumerate(
            [
                ("输出方式", self.mode, [ALL, EACH], 34),
                ("排列方式", self.layout, [AUTO, *grid_options(self.n)], 28),
                ("纸张方向", self.direction, [AUTO, "竖向", "横向"], 19),
                ("纸张", self.paper, list(PAPER_MM), 19),
            ]
        ):
            wrap.columnconfigure(i, weight=weight, uniform="controls")
            gap = (0, p(8) if i != 3 else 0)
            self.label(wrap, title, 12, MUTED).grid(row=0, column=i, sticky="w", padx=gap)
            cb = ttk.Combobox(
                wrap, state="readonly", textvariable=var, values=values, width=5, font=self.font()
            )
            cb.grid(row=1, column=i, sticky="ew", padx=gap, pady=(p(6), p(10)))
            cb.bind("<<ComboboxSelected>>", lambda e: (e.widget.selection_clear(), self.refresh()))
            self.combos.append(cb)
            if var is self.layout:
                self.grid_menu = cb
        checkrow = tk.Frame(wrap, bg=WHITE)
        checkrow.grid(row=2, column=0, columnspan=4, sticky="ew")
        self.options_list = [
            ("生成目录", self.contents),
            ("目录不计页码", self.skip_contents),
            ("底部页码", self.footer_enabled),
            ("制作封面", self.cover_enabled),
            ("每份文件另起一页", self.fresh),
            ("每份文件从 1 编号", self.restart),
        ]
        for i, (text, var) in enumerate(self.options_list):
            cb = tk.Checkbutton(
                checkrow,
                text=text,
                variable=var,
                font=self.font(),
                fg=INK,
                bg=WHITE,
                activebackground=WHITE,
                selectcolor=PALE,
                cursor="hand2",
                bd=0,
                highlightthickness=0,
                indicatoron=False,
                relief="flat",
                offrelief="flat",
                overrelief="flat",
                command=self.toggle_cover if var is self.cover_enabled else self.refresh,
            )
            cb.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, p(16)), pady=p(2))
            self.checks.append(cb)
        self.edit_button = self.button(checkrow, "编辑封面", self.edit_cover, "accent")
        self.edit_button.grid(row=1, column=2, sticky="w")

    def toggle_cover(self):
        if self.cover_enabled.get() and not self.cover:
            self.edit_cover()
        else:
            self.refresh()

    def edit_cover(self):
        if self.busy:
            return
        w, h, *_ = geometry(
            self.sources, self.paper.get(), self.n, self.layout.get(), self.direction.get()
        )
        editor = CoverEditor(self, self.cover, w, h)
        self.root.wait_window(editor)
        if editor.result is not None:
            self.cover = editor.result
            self.cover_enabled.set(True)
        elif not self.cover:
            self.cover_enabled.set(False)
        self.refresh()

    def queue(self, parent):
        p = self.p
        box = self.panel(parent)
        box.pack(fill="both", expand=True)
        tools = tk.Frame(box, bg=WHITE)
        tools.pack(fill="x", padx=p(16), pady=p(13))
        self.label(tools, "文件列表", 16, INK, True).pack(side="left")
        self.button(tools, "添加文件夹", self.add_folder).pack(side="right")
        self.button(tools, "＋ 添加 PDF", self.add_files, "accent").pack(side="right", padx=p(8))
        actions = tk.Frame(box, bg=WHITE)
        actions.pack(side="bottom", fill="x", padx=p(13), pady=p(11))
        self.actions = []
        for caption, fn in [
            ("↑ 上移", lambda: self.move(-1)),
            ("↓ 下移", lambda: self.move(1)),
            ("按名称排序", self.sort),
            ("移除", self.remove),
            ("清空", self.clear),
        ]:
            b = self.button(actions, caption, fn, "plain" if caption == "清空" else "soft", 9)
            b.pack(side="right" if caption == "清空" else "left", padx=p(3))
            self.actions.append(b)
        frame = tk.Frame(box, bg=WHITE)
        frame.pack(fill="both", expand=True, padx=p(14))
        tree = self.tree = ttk.Treeview(
            frame, show="headings", columns=("idx", "name", "count"), selectmode="browse", height=2
        )
        for key, width, text, align in [
            ("idx", 48, "顺序", "center"),
            ("name", 150, "文件名", "w"),
            ("count", 65, "页数", "center"),
        ]:
            tree.column(key, width=p(width), minwidth=p(30), anchor=align, stretch=key == "name")
            tree.heading(key, text=text, anchor=align)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True)
        tree.bind("<Delete>", lambda _: self.remove())
        tree.bind("<Double-1>", self.jump)
        tree.bind("<Return>", self.jump)
        self.empty = tk.Frame(frame, bg="#f6fafb", cursor="hand2")
        center = tk.Frame(self.empty, bg="#f6fafb")
        center.place(relx=0.5, rely=0.5, anchor="center")
        self.label(center, "＋", 30, TEAL).pack()
        self.tip = self.label(center, "点击添加，或拖入 PDF 文件和文件夹", 14, TEAL, True)
        self.tip.pack(pady=p(5))
        self.label(center, "支持多选，按文件名中的数字顺序排列", 12, MUTED).pack()
        for widget in [self.empty, center, *center.winfo_children()]:
            widget.bind("<Button-1>", lambda _: self.add_files())

    def viewer(self, parent):
        p = self.p
        box = self.panel(parent)
        box.grid(row=0, column=1, sticky="nsew")
        bar = tk.Frame(box, bg=WHITE)
        bar.pack(fill="x", padx=p(16), pady=(p(12), p(8)))
        self.label(bar, "拼版预览", 16, INK, True).pack(side="left")
        self.fixed_scale = False
        self.scale_button = self.button(bar, "统一比例", self.toggle_preview_scale, "accent", 8)
        self.scale_button.pack(side="right")
        self.scale_caption = self.label(bar, "适应窗口", 12, MUTED)
        self.scale_caption.pack(side="right", padx=p(10))
        self.format = self.label(box, "", 13, INK, True)
        self.format.pack(fill="x", padx=p(16), pady=(0, p(9)))
        self.nav = tk.Frame(box, bg=WHITE)
        self.nav.pack(side="bottom", pady=p(11))
        self.prev = self.button(self.nav, "上一页", lambda: self.turn(-1))
        self.prev.pack(side="left")
        self.page = self.label(self.nav, "", 13, INK, True)
        self.page.pack(side="left", padx=p(18))
        self.next = self.button(self.nav, "下一页", lambda: self.turn(1))
        self.next.pack(side="left")
        self.canvas = tk.Canvas(box, bg="#e6edf2", bd=0, highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True, padx=p(14))
        self.canvas.bind("<Configure>", self.schedule)
        self.canvas.bind("<MouseWheel>", lambda e: self.turn(-1 if e.delta > 0 else 1))

    def add_files(self):
        if not self.busy:
            self.add(
                filedialog.askopenfilenames(
                    title="选择 PDF 文件", filetypes=[("PDF 文件", "*.pdf")]
                )
            )

    def add_folder(self):
        if not self.busy:
            folder = filedialog.askdirectory(title="选择文件夹（仅当前层级）")
            if folder:
                self.add([folder])

    def add(self, items):
        if self.busy or not items:
            return
        seen = {s.path for s in self.sources}
        paths, errors = [], []
        for item in items:
            path = Path(item)
            try:
                if path.is_dir():
                    paths.extend(p for p in path.glob("*.pdf") if p.is_file())
                elif path.suffix.lower() == ".pdf":
                    paths.append(path)
            except OSError as exc:
                errors.append(str(exc))
        for path in sorted(paths, key=sort_key):
            try:
                path = path.resolve()
                if path not in seen:
                    self.sources.append(inspect_pdf(path))
                    seen.add(path)
            except Exception as exc:  # noqa: BLE001 - isolate unreadable files in a batch
                errors.append(f"{path.name}：{exc}")
        self.relist()
        if errors:
            messagebox.showwarning("下列文件未能添加", "\n".join(errors[:10]))
        elif not paths:
            messagebox.showinfo("添加文件", "没有找到 PDF 文件。文件夹只读取当前层级。")

    def selection(self):
        row = self.tree.selection()
        return int(row[0]) if row else -1

    def relist(self, select=0):
        self.tree.delete(*self.tree.get_children())
        for i, src in enumerate(self.sources):
            self.tree.insert(
                "", "end", iid=str(i), values=(f"{i + 1:02}", src.path.name, src.count)
            )
        if self.sources:
            key = str(min(select, len(self.sources) - 1))
            self.tree.selection_set(key)
            self.tree.focus(key)
            self.tree.see(key)
            self.empty.place_forget()
        else:
            self.empty.place(x=0, y=0, relwidth=1, relheight=1)
        self.refresh()

    def move(self, delta):
        i = self.selection()
        j = i + delta
        if not self.busy and i >= 0 and 0 <= j < len(self.sources):
            self.sources[i], self.sources[j] = self.sources[j], self.sources[i]
            self.relist(j)

    def sort(self):
        self.sources.sort(key=lambda s: sort_key(s.path))
        self.relist()

    def remove(self):
        i = self.selection()
        if i >= 0 and not self.busy:
            self.sources.pop(i)
            self.relist(i)

    def clear(self):
        self.sources.clear()
        self.relist()

    def directory(self):
        if self.folder:
            return self.folder
        if self.sources:
            return self.sources[0].path.parent / "拼版输出"
        return None

    def change_folder(self):
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self.folder = Path(path)
            self.refresh()

    def refresh(self):
        each = self.mode.get() == EACH
        for n, button in self.presets.items():
            button.configure(bg=TEAL if n == self.n else BASE, fg=WHITE if n == self.n else INK)
        self.jobs = plan(
            self.sources,
            self.paper.get(),
            self.layout.get(),
            each,
            self.fresh.get(),
            self.restart.get(),
            n=self.n,
            direction=self.direction.get(),
            contents=self.contents.get(),
            footer=self.footer_enabled.get(),
            skip_contents=self.contents.get() and self.skip_contents.get(),
            cover=self.cover if self.cover_enabled.get() else None,
        )
        self.sheets = [(job, i) for job in self.jobs for i in range(job.page_count)]
        batch = len(self.jobs) > 1
        self.name_label.config(text="批量命名" if batch else "文件名")
        self.name_hint.config(text="_01.pdf   留空沿用原名" if batch else ".pdf")
        default = Path(self.jobs[0].name).stem if len(self.jobs) == 1 else ""
        if self.output_name.get() == self.auto_name or not self.sources:
            self.output_name.set(default)
        self.auto_name = default
        self.index = 0
        self.open_btn.pack_forget()
        state = "normal" if self.sources else "disabled"
        for b in [self.go, *self.actions]:
            b.config(state=state)
        for c, (label, option) in zip(self.checks, self.options_list):
            forced = each and option in (self.fresh, self.restart)
            inactive = option is self.skip_contents and not self.contents.get()
            checked = forced or (option.get() and not inactive)
            c.config(
                state="disabled" if forced or inactive else "normal",
                fg=TEAL if option.get() else INK,
                text=("☑  " if checked else "☐  ") + label,
            )
        total = sum(s.count for s in self.sources)
        self.stats.config(
            text=f"{len(self.sources)} 份文件    ·    {total} 页   →   {len(self.sheets)} 页"
            if total
            else f"每 {self.n} 页拼成 1 页"
        )
        folder = str(self.directory() or "首份 PDF 所在目录下的“拼版输出”文件夹")
        self.where.config(
            text="保存到   " + (folder if len(folder) < 54 else folder[:4] + "…" + folder[-48:])
        )
        self.status.config(
            text=(
                "每份单独导出，均从 1 开始编号"
                if each
                else "按列表顺序合并，" + ("每份从 1 编号" if self.restart.get() else "连续编号")
            )
            + "   ·   同名文件自动加序号",
            fg=MUTED,
        )
        self.schedule()

    def jump(self, event):
        i = self.selection()
        if self.busy or i < 0:
            return
        for n, (job, idx) in enumerate(self.sheets):
            pos = idx - job.body_start
            if pos >= 0 and any(t.src == self.sources[i] for t in job.sheets[pos]):
                self.index = n
                self.schedule()
                break

    def turn(self, delta):
        if not self.busy and 0 <= self.index + delta < len(self.sheets):
            self.index += delta
            self.schedule()

    def toggle_preview_scale(self):
        self.fixed_scale = not self.fixed_scale
        self.scale_caption.configure(text="统一比例" if self.fixed_scale else "适应窗口")
        self.scale_button.configure(text="适应窗口" if self.fixed_scale else "统一比例")
        self.schedule()

    def schedule(self, event=None):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(110, self.render)

    def render(self):
        self.timer = None
        if self.busy:
            return
        c, p = self.canvas, self.p
        w, h = c.winfo_width(), c.winfo_height()
        if min(w, h) < p(50):
            return
        c.delete("all")
        cur, count = self.index, len(self.sheets)
        self.prev.config(state="normal" if cur > 0 else "disabled")
        self.next.config(state="normal" if cur + 1 < count else "disabled")
        self.page.config(text=f"{cur + 1}  /  {count}" if count else "布局示意")
        if count:
            job, sheet = self.sheets[cur]
            pw, ph, cols, rows = job.width, job.height, job.columns, job.rows
        else:
            pw, ph, cols, rows = geometry(
                [], self.paper.get(), self.n, self.layout.get(), self.direction.get()
            )
        width_mm, height_mm = pw / PT_PER_MM, ph / PT_PER_MM
        orient = "竖向" if pw < ph else "横向"
        layout = f"{cols} 列 × {rows} 行"
        if count and sheet < job.body_start:
            layout = "封面" if sheet < job.cover_count else "目录"
        self.format.config(
            text=f"{self.paper.get()} {orient}   ·   {width_mm:g} × {height_mm:g} mm   ·   {layout}"
        )
        avail_w, avail_h = w - p(28), h - p(28)
        # In comparison mode the same millimetre takes the same number of
        # pixels for every preset, even when the sheet turns through 90°.
        if self.fixed_scale:
            longest = max(max(edges) for edges in PAPER_MM.values())
            px_per_mm = min(avail_w, avail_h) / longest
            avail_w, avail_h = width_mm * px_per_mm, height_mm * px_per_mm
        zoom = min(avail_w / pw, avail_h / ph)
        if count:
            try:
                data = preview(job, sheet, avail_w, avail_h)
                self.image = tk.PhotoImage(data=data, format="PPM")
                iw, ih = self.image.width(), self.image.height()
                c.create_rectangle(
                    (w - iw) / 2 + p(2),
                    (h - ih) / 2 + p(3),
                    (w + iw) / 2 + p(2),
                    (h + ih) / 2 + p(3),
                    fill="#cfdae1",
                    outline="",
                )
                c.create_image(w / 2, h / 2, image=self.image)
                c.create_rectangle(
                    (w - iw) / 2,
                    (h - ih) / 2,
                    (w + iw) / 2,
                    (h + ih) / 2,
                    outline="#9bafbd",
                    width=p(1),
                )
            except Exception as e:  # noqa: BLE001 - show renderer errors inside the preview
                c.create_text(
                    w / 2,
                    h / 2,
                    text=f"预览失败\n{e}",
                    font=self.font(),
                    fill=MUTED,
                    width=w - p(40),
                )
            return
        iw, ih = pw * zoom, ph * zoom
        x, y = (w - iw) / 2, (h - ih) / 2
        c.create_rectangle(
            x + p(2), y + p(3), x + iw + p(2), y + ih + p(3), fill="#cfdae1", outline=""
        )
        c.create_rectangle(x, y, x + iw, y + ih, fill=WHITE, outline="#9bafbd", width=p(1))
        gap = min(iw, ih) * 0.035
        cw, ch = (iw - gap) / cols, (ih - gap) / rows
        for i in range(self.n):
            a, b = x + gap + i % cols * cw, y + gap + i // cols * ch
            c.create_rectangle(
                a, b, a + cw - gap, b + ch - gap, fill=PALE if i == 0 else "#f1f6f9", outline=""
            )
            c.create_text(
                a + (cw - gap) / 2,
                b + (ch - gap) / 2,
                text=str(i + 1),
                font=self.font(18, True),
                fill=TEAL if i == 0 else "#88a0ae",
            )

    def start(self):
        if not self.jobs or self.busy:
            return
        try:
            jobs = named_jobs(self.jobs, self.output_name.get())
        except ValueError as exc:
            messagebox.showwarning("检查文件名", str(exc), parent=self.root)
            self.name_input.focus_set()
            return
        self.name_input.configure(state="disabled")
        self.busy = True
        self.open_btn.pack_forget()
        for b in self.controls + self.checks + self.combos:
            b.config(state="disabled")
        self.go.config(text="导出中…")
        self.status.config(text="正在拼版，请稍候…", fg=TEAL)
        self.progress.config(maximum=len(self.sheets), value=0)
        self.progress.pack(side="bottom", fill="x")
        threading.Thread(target=self.write, args=(jobs, self.directory()), daemon=True).start()
        self.root.after(80, self.poll)

    def write(self, jobs, folder):
        saved, errors, offset = [], [], 0
        for job in jobs:
            try:
                saved.append(
                    export(
                        job, folder, lambda n, base=offset: self.events.put(("progress", base + n))
                    )
                )
            except Exception as e:  # noqa: BLE001 - deliver worker failures to the UI thread
                errors.append(f"{job.name}：{e}")
            offset += job.page_count
        self.events.put(("done", (saved, errors)))

    def poll(self):
        try:
            while True:
                event, data = self.events.get_nowait()
                if event == "progress":
                    self.progress.config(value=data)
                    self.status.config(text=f"正在生成第 {data} / {len(self.sheets)} 页…")
                else:
                    self.finish(*data)
                    return
        except Empty:
            self.root.after(80, self.poll)

    def finish(self, saved, errors):
        self.busy = False
        self.name_input.configure(state="normal")
        self.progress.pack_forget()
        for b in self.controls:
            b.config(state="normal")
        for b in self.combos:
            b.config(state="readonly")
        self.go.config(text="导出 PDF")
        current = self.index
        self.refresh()
        self.index = current
        if saved:
            self.last_result = saved[0] if len(saved) == 1 else saved[0].parent
            self.open_btn.config(text="打开 PDF" if len(saved) == 1 else "打开文件夹")
            self.open_btn.pack(side="right", padx=self.p(6), before=self.go)
            result = saved[0].name if len(saved) == 1 else f"{len(saved)} 份 PDF"
            self.status.config(text="已导出   " + result, fg=TEAL)
        if errors:
            if not saved:
                self.status.config(text="导出失败，请检查文件和保存目录", fg="#b4412f")
            messagebox.showerror("部分文件未导出" if saved else "导出失败", "\n".join(errors[:10]))

    def open_result(self):
        try:
            os.startfile(str(self.last_result))
        except OSError as e:
            messagebox.showerror("无法打开", str(e))

    def close(self):
        if self.busy:
            messagebox.showinfo("正在导出", "请等待文件写入完成后再关闭。")
        else:
            self.root.destroy()


def main():
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDPIAware()
    try:
        root = TkinterDnD.Tk()
    except RuntimeError:
        root = tk.Tk()
    app = Window(root)
    if len(sys.argv) > 1:
        app.add(sys.argv[1:])
    else:
        app.relist()
    root.mainloop()
