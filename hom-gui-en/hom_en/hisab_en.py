"""Tab: HISAB Protocol Explorer (English Edition)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from hijaiyyah.core.master_table import MasterTable
from hijaiyyah.gui.tabs.hisab import HISABTab

_ID_SUBTITLE = "Serialisasi Kanonik"
_EN_SUBTITLE = "  │  Canonical Serialization • Intrinsic Validation • Interoperability"


class HISABTabEN(HISABTab):
    """English wrapper over HISABTab ensuring 100% English UI headers."""

    def __init__(self, notebook: ttk.Notebook, table: MasterTable) -> None:
        super().__init__(notebook, table)
        self._translate_headers(self._tab)

    def _translate_headers(self, widget: tk.Misc) -> None:
        for child in widget.winfo_children():
            if isinstance(child, tk.Label):
                txt = str(child.cget("text"))
                if _ID_SUBTITLE in txt:
                    child.configure(text=_EN_SUBTITLE)
            self._translate_headers(child)
