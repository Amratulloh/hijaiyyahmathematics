"""HOM English desktop with a live, navigable HM-28 atlas."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Tuple

from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.gui.tabs.audit import AuditTab
from hijaiyyah.gui.tabs.bytecode import BytecodeTab, get_opcode_summary
from hijaiyyah.gui.tabs.csgi import CSGiTab
from hijaiyyah.gui.tabs.export import ExportTab
from hijaiyyah.gui.tabs.geometry import GeometryTab
from hijaiyyah.gui.tabs.hcell_pipeline import HCellTab
from hijaiyyah.gui.tabs.hisa_machine import HISAMachineTab
from hijaiyyah.gui.tabs.ide import IDETab
from hijaiyyah.gui.tabs.letter_explorer import LetterExplorerTab
from hijaiyyah.gui.tabs.string_integral import StringIntegralTab
from hijaiyyah.gui.theme import (
    APP_VERSION,
    SOFTWARE_VERSION,
    THEME,
    configure_styles,
)
from hijaiyyah.hisa.machine import HISAMachine
from hijaiyyah.language.evaluator import HCEvaluator

from .dashboard import (
    BG,
    CYAN,
    DIM,
    GOLD,
    GREEN,
    LINE,
    PANEL,
    SIDE,
    SOFT,
    TEXT,
    Overview,
    Viewport,
    button,
    font,
    icon,
    label,
    logo,
)
from .hisab_en import HISABTabEN
from .lab import Lab
from .lisan_en import LisanTabEN
from .localize import EnglishFields as FiveFieldsTab
from .localize import EnglishTheorems as TheoremTab
from .master_table_en import MasterTableTabEN
from .release_en import ReleaseTabEN

APP_TITLE_EN = "HOM    /    Hijaiyyah Operating Machine    •    English Edition"
SIDEBAR_GROUPS_EN: List[Tuple[str, List[Tuple[str, str, Optional[str]]]]] = [
    (
        "WORKSPACE",
        [
            ("overview", "Overview", None),
            ("audit", "Mathematical Audit", None),
            ("letter_explorer", "Letter Explorer", None),
            ("master_table", "Master Table", None),
            ("geometry_lab", "Geometry Lab", None),
            ("five_fields", "Five Fields (Σ-MV)", None),
            ("string_integral", "String Integral", None),
            ("theorems", "Formal Theorems", None),
        ],
    ),
    (
        "PROGRAMMING",
        [
            ("lisan_ide", "LISAN IDE", "28H"),
            ("hc_ide", "HC IDE", None),
            ("hisa_machine", "HISA Machine", None),
            ("bytecode", "Bytecode Explorer", None),
            ("hcell_pipeline", ".hcell / HPG1", "NEW"),
        ],
    ),
    (
        "SYSTEM",
        [
            ("csgi", "CSGI Skeleton", None),
            ("hisab", "HISAB Protocol", None),
            ("release", "Release & Diagnostics", None),
            ("export", "Dataset Export", None),
        ],
    ),
]


def get_overview_metrics_en() -> Dict[str, Any]:
    """Return canonical System Overview dashboard metrics (English Edition)."""
    op_summary = get_opcode_summary()
    sha = MASTER_TABLE.compute_sha256()
    return {
        "title": "System Overview",
        "subtitle": "Hijaiyyah Scientific Computing Environment — English Edition",
        "status_badge": "LOCAL SESSION",
        "software_version": SOFTWARE_VERSION,
        "dataset_version": APP_VERSION,
        "sha256": sha,
        "cards": [
            {
                "label": "Canonical Letters",
                "value": "28 / 28",
                "sub": "HM-28 sealed dataset",
                "accent": THEME.highlight,
            },
            {
                "label": "Hybit Dimensions",
                "value": "18D",
                "sub": "504 integer values",
                "accent": THEME.gold,
            },
            {
                "label": "H-ISA Catalog",
                "value": str(op_summary["unique_opcodes"]),
                "sub": (
                    f"{op_summary['rtl_implemented']} RTL · {op_summary['software_only']} SW-only"
                ),
                "accent": THEME.highlight,
            },
            {
                "label": "Archived board samples",
                "value": "16 / 16",
                "sub": "Tang Nano 20K · 29.86 MHz",
                "accent": THEME.success,
            },
        ],
        "pipeline_stages": [
            ("01", "Lisan / HC", "28-Letter & HC Source"),
            ("02", "CellIR", "DAG/CFG & 2-Layer Proof"),
            ("03", "4-B′", "Static CFG & Mask"),
            ("04", "HPG1 v2", "7-Word + CHECKSUM32"),
            ("05", "HVM / FPGA", "4-Way Silicon Parity"),
        ],
    }


class HOMAppEN:
    """Desktop workspaces share the same engine objects and preserve tab state."""

    def __init__(self, initial_view="overview"):
        self._table = MASTER_TABLE
        self._machine = HISAMachine(self._table)
        self._evaluator = HCEvaluator()
        self.metrics = get_overview_metrics_en()
        self._root = root = tk.Tk()
        root.title(APP_TITLE_EN)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.minsize(min(900, sw - 16), min(630, sh - 80))
        w, h = min(1580, sw - 32), min(972, sh - 88)
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h - 64) // 2)}")
        root.configure(bg=BG)
        self.brand = logo(root, "hom", 54)
        self.mark = logo(root, "sail", 44)
        self.hmcl = logo(root, "hmcl", 92)
        root.iconphoto(True, self.brand)
        self._tab_index_by_key = {}
        self._nav_buttons = {}
        self._active_key = ""
        self._nav_shape = None
        self._collapsed = None
        self._compact_choice = None
        configure_styles()
        self._theme()
        self._shell()
        self._panels()
        self._responsive(w)
        root.bind(
            "<Configure>",
            lambda e: self._responsive(e.width) if e.widget is root else None,
            add="+",
        )
        root.bind("<Control-k>", self.search)
        root.bind("<Control-K>", self.search)
        root.bind(
            "<F11>", lambda e: root.attributes("-fullscreen", not root.attributes("-fullscreen"))
        )
        root.bind("<Escape>", lambda e: root.attributes("-fullscreen", False), add="+")
        self.select_view(initial_view if initial_view in self._tab_index_by_key else "overview")

    def _theme(self):
        s = ttk.Style()
        for name in ("TNotebook", "Hidden.TNotebook", "LisanEN.TNotebook"):
            s.configure(name, borderwidth=0, bordercolor=BG, lightcolor=BG, darkcolor=BG)
        s.layout("Hidden.TNotebook", [("Notebook.client", {"sticky": "nswe"})])
        s.configure("LisanEN.TNotebook.Tab", lightcolor=LINE, darkcolor=LINE, bordercolor=LINE)
        s.configure(
            "TButton",
            background=SOFT,
            foreground=TEXT,
            padding=(9, 6),
            font=font(13),
            bordercolor=LINE,
        )
        s.configure("Treeview", rowheight=27, font=font(13))
        s.configure("Treeview.Heading", font=font(12, True), padding=6)
        s.configure("TNotebook.Tab", padding=(10, 7), font=font(13, True))
        for shape in ("Vertical", "Horizontal"):
            s.configure(
                f"{shape}.TScrollbar",
                background=LINE,
                arrowcolor=DIM,
                troughcolor=SIDE,
                bordercolor=SIDE,
                lightcolor=LINE,
                darkcolor=LINE,
                arrowsize=13,
            )

    def _shell(self):
        self.sidebar = side = tk.Frame(self._root, bg=SIDE, width=226)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        header = tk.Frame(side, bg=SIDE, height=88)
        header.pack(fill="x")
        header.pack_propagate(False)
        self.home = tk.Button(
            header,
            image=self.brand,
            bg=SIDE,
            bd=0,
            relief="flat",
            activebackground=SIDE,
            cursor="hand2",
            command=lambda: self.select_view("overview"),
        )
        self.home.pack(side="left", padx=(11, 8))
        self.title = tk.Frame(header, bg=SIDE)
        self.title.pack(side="left")
        label(self.title, "HOM", 24, TEXT, True).pack(anchor="w")
        label(self.title, "Operating Machine", 12, DIM).pack(anchor="w")
        brand = tk.Frame(side, bg=SIDE, height=66)
        brand.pack(side="bottom", fill="x")
        brand.pack_propagate(False)
        self.sail = label(brand, "", image=self.mark)
        self.sail.pack(side="left", padx=(14, 4))
        self.wordmark = label(brand, "", image=self.hmcl)
        self.wordmark.pack(side="left")
        tk.Frame(side, bg=LINE, height=1).pack(side="bottom", fill="x", padx=12)
        nav = self.nav = tk.Canvas(side, bg=SIDE, highlightthickness=0, bd=0)
        nav.pack(fill="both", expand=True)
        inner = self.nav_body = tk.Frame(nav, bg=SIDE)
        slot = nav.create_window(0, 0, window=inner, anchor="nw")
        nav.bind("<Configure>", lambda e: nav.itemconfigure(slot, width=e.width))
        inner.bind("<Configure>", lambda e: nav.configure(scrollregion=(0, 0, e.width, e.height)))
        self.nav_labels = []
        self.icons = {}
        self.rows = {}
        self.names = {}
        for group, items in SIDEBAR_GROUPS_EN:
            legend = label(inner, group, 11, "#829ab4", code=True, anchor="w")
            legend.pack(fill="x", padx=19, pady=(12, 5))
            self.nav_labels.append((legend, group))
            for key, title, _ in items:
                n = len(self.names)
                self.names[key] = (group, title)
                self.icons[key] = (icon(inner, n, DIM), icon(inner, n, CYAN))
                row = tk.Frame(inner, bg=SIDE)
                row.pack(fill="x", padx=9, pady=1)
                bar = tk.Frame(row, width=3, bg=SIDE)
                bar.pack(side="left", fill="y")
                self.rows[key] = (row, bar)
                btn = tk.Button(
                    row,
                    command=lambda k=key: self.select_view(k),
                    bd=0,
                    relief="flat",
                    font=font(13),
                    fg=DIM,
                    anchor="w",
                    image=self.icons[key][0],
                    compound="left",
                    padx=10,
                    pady=6,
                    bg=SIDE,
                    activebackground=LINE,
                    activeforeground=CYAN,
                    highlightthickness=0,
                    cursor="hand2",
                )
                btn.pack(fill="x")
                btn.bind("<Enter>", lambda e, k=key: self.hover(k, True))
                btn.bind("<Leave>", lambda e, k=key: self.hover(k, False))
                btn.bind("<FocusIn>", lambda e, k=key: self._reveal(k))
                self._nav_buttons[key] = btn
        for obj in [nav, inner, *self._nav_buttons.values(), *(i for i, g in self.nav_labels)]:
            obj.bind("<MouseWheel>", lambda e: nav.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.tip = label(self._root, "", 13, TEXT, True)
        self.tip.configure(bg=LINE, padx=12, pady=7)
        tk.Frame(self._root, bg=LINE, width=1).pack(side="left", fill="y")
        main = tk.Frame(self._root, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        top = tk.Frame(main, bg=SIDE, height=57)
        top.pack(fill="x")
        top.pack_propagate(False)
        menu = button(top, "☰", self.collapse)
        menu.pack(side="left", padx=(20, 13))
        self.crumb = label(top, "", 13, DIM)
        self.crumb.pack(side="left")
        self.heading = label(top, "", 14, TEXT, True)
        self.heading.pack(side="left", padx=(8, 2))
        button(top, "Find module     Ctrl K", self.search).pack(side="right", padx=(12, 20))
        label(top, "●  LOCAL", 12, GREEN, code=True).pack(side="right", padx=6)
        self.lab_title = label(top, "Hijaiyyah Mathematical Computing Laboratory", 17, GOLD, True)

        def fit_header(event):
            # Center against the entire header, independent of the active module.
            width = event.width
            if width < 1020:
                self.crumb.pack_forget()
            elif not self.crumb.winfo_manager():
                self.crumb.pack(side="left", before=self.heading)
            if width < 900:
                if self.lab_title.winfo_manager() != "pack":
                    self.lab_title.place_forget()
                    self.lab_title.pack(side="top", before=menu, pady=(5, 0))
                    top.configure(height=74)
            else:
                if self.lab_title.winfo_manager() != "place":
                    self.lab_title.pack_forget()
                    self.lab_title.place(relx=0.5, rely=0.5, anchor="center")
                    top.configure(height=57)
            self.lab_title.configure(font=font(17 if width >= 1100 else 15, True))

        top.bind("<Configure>", fit_header)
        tk.Frame(main, bg=LINE, height=1).pack(fill="x")
        self.lab = Lab(main, self)
        self._nb = ttk.Notebook(main, style="Hidden.TNotebook")
        self._nb.pack(fill="both", expand=True)

    def _panels(self):
        root, table, ev = self._root, self._table, self._evaluator
        self.views = {}

        def add(key, cls, width, height, *args):
            container = Viewport(self._nb, self.names[key][1], (width, height))
            self.views[key] = container
            return cls(container.nb, *args)

        add("audit", AuditTab, 1040, 590, table, ev, root)
        self.explorer = add("letter_explorer", LetterExplorerTab, 1150, 790, table)
        add("master_table", MasterTableTabEN, 945, 450, table)
        add("geometry_lab", GeometryTab, 1080, 600, table, ev)
        add("five_fields", FiveFieldsTab, 1000, 600, table, ev)
        add("string_integral", StringIntegralTab, 1160, 600, table, ev)
        add("theorems", TheoremTab, 930, 550, table, ev, root)
        self._lisan_tab = add("lisan_ide", LisanTabEN, 1120, 812, root)
        add("hc_ide", IDETab, 1250, 815, root)
        add("hisa_machine", HISAMachineTab, 1220, 865, self._machine)
        add("bytecode", BytecodeTab, 960, 620)
        add("hcell_pipeline", HCellTab, 1260, 775, root)
        add("csgi", CSGiTab, 765, 560, table)
        add("hisab", HISABTabEN, 1150, 955, table)
        self._release_tab = add("release", ReleaseTabEN, 1050, 535, table, root)
        add("export", ExportTab, 770, 515, table)
        self.overview = Overview(self._nb, self)
        self._nb.insert(0, self._nb.tabs()[-1])
        self._tab_index_by_key = {"overview": 0, **{k: i + 1 for i, k in enumerate(self.views)}}

    def _responsive(self, width):
        collapsed = self._compact_choice if self._compact_choice is not None else width < 1190
        height = self._root.winfo_height()
        # Reserve header, footer and three group captions before distributing row padding.
        count = len(self._nav_buttons)
        padding = max(0, min(7, (height - 258 - count * 22) // (2 * count)))
        shape = (collapsed, padding)
        if self._nav_shape == shape:
            return
        self._nav_shape = shape
        self._collapsed = collapsed
        self.sidebar.configure(width=74 if collapsed else 226)
        if collapsed:
            self.title.pack_forget()
            self.wordmark.pack_forget()
        else:
            self.title.pack(side="left")
            self.wordmark.pack(side="left")
        for widget, title in self.nav_labels:
            widget.configure(text="—" if collapsed else title)
        for key, btn in self._nav_buttons.items():
            btn.configure(
                text=" " if collapsed else "   " + self.names[key][1],
                pady=padding,
                anchor="center" if collapsed else "w",
            )

    def collapse(self):
        self._compact_choice = not self._collapsed
        self._responsive(self._root.winfo_width())

    def hover(self, key, on):
        btn = self._nav_buttons[key]
        if key != self._active_key:
            btn.configure(bg=SOFT if on else SIDE, fg=TEXT if on else DIM)
        if on and self._collapsed:
            self.tip.configure(text=self.names[key][1])
            self.tip.place(x=73, y=btn.winfo_rooty() - self._root.winfo_rooty())
            self.tip.lift()
        else:
            self.tip.place_forget()

    def _reveal(self, key):
        row = self.rows[key][0]
        top = row.winfo_y()
        height = max(1, self.nav_body.winfo_height())
        bottom = top + row.winfo_height()
        lo, hi = self.nav.yview()
        if top < lo * height:
            self.nav.yview_moveto(top / height)
        elif bottom > hi * height:
            self.nav.yview_moveto((bottom - self.nav.winfo_height() + 3) / height)

    def select_view(self, key):
        if key not in self._tab_index_by_key:
            return
        self._nb.select(self._tab_index_by_key[key])
        self.lab.select(key)
        self._active_key = key
        group, title = self.names[key]
        self.crumb.configure(text=f"{group.title()}    /")
        self.heading.configure(text=title)
        for k, btn in self._nav_buttons.items():
            active = k == key
            self.rows[k][1].configure(bg=CYAN if active else SIDE)
            btn.configure(
                image=self.icons[k][int(active)],
                fg=CYAN if active else DIM,
                bg="#153041" if active else SIDE,
                font=font(13, active),
            )
        self._root.after_idle(lambda: self._reveal(key))
        if key == "overview":
            self.overview.orbit.focus_set()

    def search(self, event=None):
        win = tk.Toplevel(self._root, bg=PANEL, padx=15, pady=15)
        win.transient(self._root)
        win.title("Find module")
        left = self._root.winfo_rootx() + max(0, self._root.winfo_width() // 2 - 215)
        win.geometry(f"430x400+{left}+{self._root.winfo_rooty() + 70}")
        query = tk.StringVar(win)
        field = tk.Entry(
            win,
            textvariable=query,
            font=font(17),
            bg=SIDE,
            fg=TEXT,
            insertbackground=CYAN,
            relief="flat",
        )
        field.pack(fill="x", ipady=7, pady=(0, 12))
        results = tk.Listbox(
            win,
            font=font(16),
            fg=TEXT,
            bg=PANEL,
            selectbackground=LINE,
            selectforeground=CYAN,
            highlightthickness=0,
            bd=0,
            activestyle="none",
            exportselection=False,
        )
        results.pack(fill="both", expand=True)
        keys = []

        def refresh(*args):
            text = query.get().strip().lower()
            keys[:] = [k for k, (g, v) in self.names.items() if text in f"{k} {g} {v}".lower()]
            results.delete(0, "end")
            for k in keys:
                results.insert("end", "  " + self.names[k][1])
            if keys:
                results.selection_set(0)

        def open_view(e):
            if results.curselection():
                key = keys[results.curselection()[0]]
                win.destroy()
                self.select_view(key)

        def move(e):
            if not keys:
                return
            n = (results.curselection() or (0,))[0]
            i = (n + (1 if e.keysym == "Down" else -1)) % len(keys)
            results.selection_clear(0, "end")
            results.selection_set(i)
            results.see(i)
            return "break"

        query.trace_add("write", refresh)
        field.bind("<Down>", move)
        field.bind("<Up>", move)
        win.bind("<Return>", open_view)
        results.bind("<ButtonRelease-1>", open_view)
        win.bind("<Escape>", lambda e: win.destroy())
        refresh()
        field.focus_set()
        win.grab_set()
        return "break"

    def run(self):
        self._root.mainloop()


def main(initial_view="overview"):
    HOMAppEN(initial_view).run()
