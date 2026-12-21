"""HOM English desktop overview and responsive workbench host."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from hijaiyyah.core.constants import V18_SLOTS
from hijaiyyah.core.guards import compute_rho, compute_U, guard_check

from .orbit import CYAN, GOLD, NIGHT, Orbit

BG = "#090f1c"
SIDE = "#0d1627"
PANEL = "#101d30"
LINE = "#24374e"
TEXT = "#edf5ff"
DIM = "#99aec6"
SOFT = "#14263c"
GREEN = "#6ae1b4"
ASSETS = Path(__file__).resolve().parents[1] / "assets"


def font(n, bold=False):
    return ("Segoe UI", -n, "bold" if bold else "normal")


def mono(n):
    return ("Consolas", -n)


def logo(parent, name, w):
    # Preserve the original PNGs. Limit transparent margins only for layout.
    with Image.open(ASSETS / f"{name}.png") as im:
        im = im.crop(im.getbbox())
        size = (w, round(im.height * w / im.width))
        return ImageTk.PhotoImage(im.resize(size, Image.Resampling.LANCZOS), master=parent)


def label(parent, text, size=13, color=TEXT, bold=False, code=False, **kw):
    return tk.Label(
        parent,
        text=text,
        bg=parent["bg"],
        fg=color,
        bd=0,
        padx=0,
        pady=0,
        font=mono(size) if code else font(size, bold),
        **kw,
    )


def button(parent, text, command, primary=False, **kw):
    return tk.Button(
        parent,
        text=text,
        command=command,
        cursor="hand2",
        bd=0,
        bg=CYAN if primary else SOFT,
        fg=BG if primary else TEXT,
        activebackground="#a0f5f7" if primary else LINE,
        activeforeground=BG if primary else CYAN,
        relief=tk.FLAT,
        highlightthickness=0,
        font=font(13, True),
        padx=12,
        pady=6,
        **kw,
    )


def panel(parent, bg=PANEL):
    return tk.Frame(parent, bg=bg, highlightbackground=LINE, highlightthickness=1)


def icon(parent, index, color):
    """Small outline icons, independent of the computer's installed symbol fonts."""
    im = Image.new("RGBA", (80, 80))
    d = ImageDraw.Draw(im)

    def line(*points):
        d.line([(x * 4, y * 4) for x, y in points], fill=color, width=6, joint="curve")

    def circle(x, y, r):
        d.ellipse(((x - r) * 4, (y - r) * 4, (x + r) * 4, (y + r) * 4), outline=color, width=6)

    def box(x, y, w, h):
        d.rounded_rectangle(
            (x * 4, y * 4, (x + w) * 4, (y + h) * 4), radius=5, outline=color, width=6
        )

    if index == 0:
        for x in (2, 11):
            for y in (2, 11):
                box(x, y, 6, 6)
    elif index == 1:
        circle(10, 10, 8)
        line((6, 10), (9, 13), (14, 7))
    elif index == 2:
        circle(8, 8, 6)
        line((13, 13), (18, 18))
    elif index == 3:
        box(2, 3, 16, 14)
        line((2, 8), (18, 8))
        line((8, 8), (8, 17))
        line((2, 12), (18, 12))
    elif index == 4:
        line((10, 1), (18, 6), (18, 14), (10, 19), (2, 14), (2, 6), (10, 1))
        line((2, 6), (10, 11), (18, 6))
        line((10, 11), (10, 19))
    elif index == 5:
        for y in (6, 10, 14):
            line((3, y), (10, y + 4), (17, y))
        line((3, 6), (10, 2), (17, 6))
    elif index == 6:
        line((16, 3), (4, 3), (11, 10), (4, 17), (16, 17))
    elif index == 7:
        line((2, 4), (10, 6), (18, 4), (18, 16), (10, 18), (2, 16), (2, 4))
        line((10, 6), (10, 18))
    elif index == 8:
        line((6, 5), (1, 10), (6, 15))
        line((14, 5), (19, 10), (14, 15))
        line((12, 2), (8, 18))
    elif index == 9:
        box(1, 3, 18, 14)
        line((4, 7), (7, 10), (4, 13))
        line((10, 13), (15, 13))
    elif index == 10:
        box(4, 4, 12, 12)
        box(8, 8, 4, 4)
        for v in (7, 13):
            for a, b in ((1, 4), (16, 19)):
                line((v, a), (v, b))
                line((a, v), (b, v))
    elif index == 11:
        for j in (3, 7, 13, 17):
            line((j, 4), (j, 16))
        line((7, 4), (10, 4), (10, 16), (7, 16))
    elif index == 12:
        box(4, 2, 12, 16)
        line((7, 7), (13, 7))
        line((7, 11), (13, 11))
    elif index == 13:
        for v in ((10, 4), (4, 15), (16, 15)):
            circle(*v, 2.6)
        line((8, 6), (5, 12))
        line((12, 6), (15, 12))
        line((7, 15), (13, 15))
    elif index == 14:
        line((2, 7), (17, 7), (13, 3))
        line((18, 13), (3, 13), (7, 17))
    elif index == 15:
        line((2, 4), (10, 1), (18, 4), (17, 12), (10, 19), (3, 12), (2, 4))
        line((6, 9), (9, 12), (14, 7))
    else:
        line((2, 12), (2, 17), (18, 17), (18, 12))
        line((10, 2), (10, 13))
        line((5, 8), (10, 13), (15, 8))
    return ImageTk.PhotoImage(im.resize((18, 18), Image.Resampling.LANCZOS), master=parent)


class Viewport:
    """Scroll only when a shared desktop panel cannot fit at its usable size."""

    def __init__(self, nb, title, minimum):
        page = ttk.Frame(nb)
        nb.add(page, text=title)
        self.frame = page
        self.minimum = minimum
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)
        self.canvas = c = tk.Canvas(page, bg=BG, bd=0, highlightthickness=0, width=10, height=10)
        c.grid(row=0, column=0, sticky="nsew")
        self.x = ttk.Scrollbar(page, orient="horizontal", command=c.xview)
        self.y = ttk.Scrollbar(page, command=c.yview)
        c.configure(xscrollcommand=self.x.set, yscrollcommand=self.y.set)
        self.nb = ttk.Notebook(c, style="Hidden.TNotebook")
        self.item = c.create_window(0, 0, anchor="nw", window=self.nb)
        page.bind("<Configure>", self.resize)
        c.bind("<Configure>", self.resize)

    def resize(self, event):
        if self.frame.winfo_width() < 3:
            return
        w, h = self.frame.winfo_width(), self.frame.winfo_height()
        mw, mh = self.minimum
        sx, sy = self.x.winfo_reqheight(), self.y.winfo_reqwidth()
        scroll_x = w < mw or (h < mh and w - sy < mw)
        scroll_y = h < mh or (scroll_x and h - sx < mh)
        if scroll_x:
            self.x.grid(row=1, column=0, sticky="ew")
        else:
            self.x.grid_remove()
        if scroll_y:
            self.y.grid(row=0, column=1, sticky="ns")
        else:
            self.y.grid_remove()
        width, height = max(mw, w - sy * scroll_y), max(mh, h - sx * scroll_x)
        self.canvas.itemconfigure(self.item, width=width, height=height)
        self.canvas.configure(scrollregion=(0, 0, width, height))


class Overview:
    def __init__(self, nb, app):
        self.app = app
        self.entries = list(app._table.all_entries())
        self.index = 4
        page = tk.Frame(nb, bg=BG, padx=22, pady=16)
        nb.add(page, text="Overview")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        top = tk.Frame(page, bg=BG)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        label(top, "Alphabet atlas", 29, TEXT, True).pack(side="left")
        label(top, "  /   HM-28", 16, DIM, code=True).pack(side="left", pady=(8, 0))
        button(top, "Open LISAN IDE    ›", lambda: app.select_view("lisan_ide"), True).pack(
            side="right"
        )
        scene = panel(page, NIGHT)
        scene.grid(row=1, column=0, sticky="nsew")
        tools = tk.Frame(scene, bg=NIGHT, padx=15, pady=11)
        tools.pack(fill="x")
        label(tools, "●  3D VIEW", 12, CYAN, code=True).pack(side="left")
        self.orbit = Orbit(scene, self.entries, self.choose)
        for caption, act in [
            ("Reset", self.orbit.reset),
            ("+", lambda: self.orbit.scale_by(1.1)),
            ("−", lambda: self.orbit.scale_by(1 / 1.1)),
        ]:
            button(tools, caption, act).pack(side="right", padx=(4, 0))
        self.play = button(tools, "Rotate", self.orbit.toggle)
        self.play.pack(side="right", padx=4)
        self.orbit.on_play = lambda: self.play.configure(
            text="Pause" if self.orbit.playing else "Rotate"
        )
        label(
            scene, "Drag to orbit     /     Scroll to zoom     /     Select a letter", 12, DIM
        ).pack(side="bottom", pady=12)
        self.orbit.pack(fill="both", expand=True)
        inspector = panel(page)
        inspector.grid(row=1, column=1, sticky="nsew", padx=(16, 0))
        self.inspect = inspector
        inspector.columnconfigure(0, weight=1)
        inspector.rowconfigure(4, weight=1)
        row = tk.Frame(inspector, bg=PANEL)
        row.grid(row=0, column=0, padx=17, pady=(14, 8), sticky="ew")
        self.number = label(row, "", 12, GOLD, code=True)
        self.number.pack(side="left")
        for title, delta in (("›", 1), ("‹", -1)):
            button(row, title, lambda d=delta: self.choose((self.index + d) % 28)).pack(
                side="right", padx=2
            )
        entry = tk.Frame(inspector, bg=PANEL)
        entry.grid(row=1, column=0, padx=17, pady=(0, 9), sticky="ew")
        self.glyph = label(entry, "", 50, GOLD, bold=True, width=2)
        self.glyph.configure(font=("Arial", -50, "bold"), bg="#262735")
        self.glyph.pack(side="left", padx=(0, 13))
        self.name = label(entry, "", 24, bold=True)
        self.name.pack(anchor="w")
        self.guard = label(entry, "", 12, GREEN)
        self.guard.pack(anchor="w")
        self.metrics = []
        m = tk.Frame(inspector, bg=LINE)
        m.grid(row=2, column=0, sticky="ew", padx=17, pady=6)
        for k, t in enumerate(("Turning", "U", "Residue")):
            m.columnconfigure(k, weight=1, uniform="stats")
            cell = tk.Frame(m, bg=SIDE, pady=6)
            cell.grid(row=0, column=k, sticky="ew", padx=(int(k != 0), 0))
            label(cell, t, 12, DIM).pack()
            val = label(cell, "", 19, TEXT, code=True)
            val.pack()
            self.metrics.append(val)
        label(inspector, "Vector components", 14, TEXT, True).grid(
            row=3, column=0, sticky="w", padx=18, pady=(10, 0)
        )
        self.chart = tk.Canvas(inspector, bg=PANEL, highlightthickness=0, width=253, height=104)
        self.chart.grid(row=4, column=0, padx=16, pady=5, sticky="nsew")
        self.chart.bind("<Configure>", lambda e: self.plot())
        button(inspector, "Inspect letter    →", self.inspect_letter).grid(
            row=5, column=0, sticky="ew", padx=17, pady=(6, 16)
        )
        strip = tk.Frame(page, bg=BG)
        strip.grid(row=2, columnspan=2, sticky="ew", pady=(16, 0))
        for i, (_tag, num, txt, key) in enumerate(
            [
                ("01", len(self.entries), "Master table", "master_table"),
                ("02", len(self.entries[0].vector), "Dimensions", "geometry_lab"),
                ("03", app.metrics["cards"][2]["value"], "H-ISA opcodes", "bytecode"),
                ("04", len(app._lisan_tab._catalog["tags"]), "LISAN tags", "lisan_ide"),
            ]
        ):
            strip.columnconfigure(i, weight=1, uniform="metrics")
            cell = panel(strip)
            cell.grid(row=0, column=i, sticky="ew", padx=(0 if not i else 5, 0 if i == 3 else 5))
            label(cell, str(num), 23, CYAN if i != 1 else GOLD, code=True).pack(
                side="left", padx=(13, 8), pady=13
            )
            label(cell, "↗", 15, DIM).pack(side="right", padx=9)
            label(cell, txt, 13, TEXT, True).pack(side="left")
            for child in [cell, *cell.winfo_children()]:
                child.configure(cursor="hand2")
                child.bind("<Button-1>", lambda e, k=key: self.shortcut(k))

        # Preserve the atlas and inspector on short screens. These four shortcuts
        # duplicate destinations that remain available in the sidebar.
        def fit_shortcuts(event):
            if event.height < 600:
                strip.grid_remove()
            elif not strip.winfo_manager():
                strip.grid()

        page.bind("<Configure>", fit_shortcuts)
        self.choose(self.index)

    def shortcut(self, key):
        self.app.select_view(key)
        if key == "lisan_ide":
            self.app._lisan_tab._right_nb.select(4)

    def choose(self, index):
        self.index = index
        e = self.entries[index]
        self.number.configure(text=f"LETTER  {e.index:02} / 28")
        self.glyph.configure(text=e.char)
        self.name.configure(text=e.name)
        ok = guard_check(e)
        self.guard.configure(
            text="●  Guards passed" if ok else "●  Check failed", fg=GREEN if ok else GOLD
        )
        for val, number in zip(
            self.metrics, (e.vector[0], compute_U(e), compute_rho(e)), strict=True
        ):
            val.configure(text=str(number))
        self.orbit.active = index
        self.orbit.invalidate()
        self.plot()

    def inspect_letter(self):
        self.app.select_view("letter_explorer")
        self.app.explorer._select(self.entries[self.index])

    def plot(self):
        cv = self.chart
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 20:
            return
        row = h / 9
        maximum = max(max(e.vector) for e in self.entries)
        for i, (name, n) in enumerate(zip(V18_SLOTS, self.entries[self.index].vector, strict=True)):
            x = w // 2 * (i // 9) + 3
            y = (i % 9 + 0.5) * row
            before = x + 30
            after = x + w // 2 - 29
            cv.create_text(x, y, text=name, font=mono(12), anchor="w", fill=DIM)
            cv.create_line(before, y, after, y, fill=LINE, width=4)
            if n:
                cv.create_line(
                    before,
                    y,
                    before + (after - before) * n / maximum,
                    y,
                    fill=GOLD if i == 0 else CYAN,
                    width=4,
                )
            cv.create_text(after + 16, y, text=str(n), anchor="e", font=mono(12), fill=TEXT)
