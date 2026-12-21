"""Tab: Master Table (English Edition) — treeview of all 28 canonical letters."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from hijaiyyah.core.constants import V18_SLOTS
from hijaiyyah.core.master_table import MasterTable
from hijaiyyah.gui.theme import THEME

TABLE_COLUMNS_EN = ["#", "Letter", "Name", *list(V18_SLOTS)]


class MasterTableTabEN:
    """100% English Master Table workbench displaying all 28 canonical 18D vectors."""

    def __init__(self, notebook: ttk.Notebook, table: MasterTable) -> None:
        self._table = table
        self._tab = ttk.Frame(notebook)
        notebook.add(self._tab, text="  ▦ Master Table  ")
        self._build()

    def _build(self) -> None:
        frame = ttk.Frame(self._tab)
        frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        tree = ttk.Treeview(frame, columns=TABLE_COLUMNS_EN, show="headings", height=28)
        for col in TABLE_COLUMNS_EN:
            w = 60 if col in ("#", "Letter", "Name") else 40
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=tk.CENTER)

        tree.tag_configure("odd", background=THEME.text_bg)
        tree.tag_configure("even", background=THEME.bg)

        for i, entry in enumerate(self._table.all_entries()):
            tag = "even" if i % 2 == 0 else "odd"
            tree.insert(
                "",
                tk.END,
                values=[entry.index, entry.char, entry.name, *entry.vector],
                tags=(tag,),
            )
        sb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        tree.pack(fill=tk.BOTH, expand=True)
