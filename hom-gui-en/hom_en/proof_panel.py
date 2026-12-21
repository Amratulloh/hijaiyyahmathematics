"""Interactive, scoped evidence for the English LISAN editor."""

from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog

from .dashboard import BG, CYAN, DIM, GOLD, SIDE, TEXT, button, label
from .refinement import DEMO, OutsideFragment, validate

ROOT = Path(__file__).resolve().parents[2]


def check_source(source, rtl):
    result = validate(source, rtl=rtl)
    return (
        "TRANSLATION CHECK PASSED   /   one program\n\n"
        f"H-ISA words      {result['words']}\n"
        f"PRINT output     {result['prints']}\n"
        f"HPG1 SHA-256     {result['hpg1']}\n\n"
        "Independent source and word checks, HPG1, evaluator and HVM passed.\n"
        + ("Icarus RTL simulation matched.\n" if rtl else "RTL was not requested.\n")
        + "This check covers only the submitted program. No physical board was used."
    )


def run_suite(lean):
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(ROOT / "formal" / "verify.py"),
            "--lean",
            lean,
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf8",
        errors="replace",
        check=False,
        timeout=1100,
    )
    return (
        "INCOMPLETE\n" if proc.returncode else "SCOPED CHECKS PASSED\n"
    ) + proc.stdout[-3500:]


class ProofPanel:
    def __init__(self, root, source):
        self.source = source
        self.win = win = tk.Toplevel(root, bg=BG)
        win.title("LISAN   /   Compiler and FPGA evidence")
        win.geometry(
            f"{min(925, root.winfo_screenwidth() - 35)}x{min(625, root.winfo_screenheight() - 86)}"
        )
        win.minsize(680, 460)
        self.results = queue.Queue()
        self.busy = False
        label(win, "Compiler & FPGA verification", 22, TEXT, True).pack(
            anchor="w", padx=20, pady=(16, 4)
        )
        label(
            win,
            "PARTIAL   /   Full compiler-to-board equivalence remains open",
            14,
            GOLD,
            True,
        ).pack(anchor="w", padx=20)
        label(
            win, "32-bit arithmetic   ·   PRINT, literals, ADD and SUB", 14, CYAN
        ).pack(anchor="w", padx=20, pady=(12, 4))
        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=17, pady=6)
        self.rtl = tk.BooleanVar(value=False)
        self.actions = []
        for name, action in (
            ("Check demo", self.demo),
            ("Check editor", self.editor),
            ("Run proof suite", self.suite),
        ):
            b = button(row, name, action, primary=not self.actions)
            b.pack(side="left", padx=3)
            self.actions.append(b)
        tk.Checkbutton(
            row,
            text="Add RTL to program check",
            variable=self.rtl,
            bg=BG,
            fg=TEXT,
            selectcolor=SIDE,
            activebackground=BG,
            activeforeground=CYAN,
        ).pack(side="left", padx=5)
        links = tk.Frame(win, bg=BG)
        links.pack(side="bottom", fill="x", padx=16, pady=10)
        for title, name in (
            ("Scope & instructions", "README.md"),
            ("Lean model", "Arithmetic.lean"),
            ("RTL checker", "check.v"),
            ("Archived run", "evidence.json"),
        ):
            button(links, title, lambda n=name: self.read(n)).pack(side="left", padx=3)
        button(
            links, "Folder", lambda: webbrowser.open((ROOT / "formal").as_uri())
        ).pack(side="right")
        self.status = label(win, "NOT RUN   /   Local session", 13, DIM, True)
        self.status.pack(anchor="w", padx=20, pady=6)
        frame = tk.Frame(win, bg=SIDE)
        frame.pack(fill="both", expand=True, padx=20)
        self.text = tk.Text(
            frame,
            bg=SIDE,
            fg=TEXT,
            wrap="word",
            font=("Consolas", 11),
            padx=14,
            pady=12,
            borderwidth=0,
            highlightthickness=0,
        )
        scroll = tk.Scrollbar(frame, command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(fill="both", expand=True)
        self.write(
            "Check demo   /   two PRINT statements\n\n"
            + DEMO
            + "\n\n4294967295 + 1  →  0\n2 − 4           →  4294967294\n\n"
            "Check editor examines a copy of your source. Unsupported programs are reported as outside scope.\n\n"
            "Run proof suite checks the Lean theorems, Z3 literal paths and two Yosys SAT obligations, "
            "then runs the demo in Icarus. Requires Lean 3.51.1, Z3, Yosys and Icarus Verilog. "
            "No upload or FPGA programming is performed."
        )

    def write(self, value):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", value)
        self.text.see("1.0")
        self.text.configure(state="disabled")

    def read(self, name):
        if self.busy:
            return
        self.status.configure(
            text="REFERENCE   /   " + name + "   •   not a live check"
        )
        try:
            self.write((ROOT / "formal" / name).read_text("utf8"))
        except OSError as exc:
            self.write(str(exc))

    def editor(self):
        self.start(check_source, self.source(), self.rtl.get())

    def demo(self):
        self.start(check_source, DEMO, self.rtl.get())

    def suite(self):
        lean = os.environ.get("HOM_LEAN") or shutil.which("lean")
        if not lean:
            lean = filedialog.askopenfilename(
                parent=self.win, title="Select Lean 3.51.1 executable"
            )
        if lean:
            self.start(run_suite, lean)

    def start(self, fn, *args):
        if self.busy:
            return
        self.busy = True
        for b in self.actions:
            b.configure(state="disabled")
        self.status.configure(text="RUNNING   /   Local tools")
        self.write("Checking…")
        results = self.results

        def work():
            try:
                result = fn(*args)
            except OutsideFragment as exc:
                result = "OUTSIDE SCOPE\n" + str(exc)
            except Exception as exc:  # noqa: BLE001 - worker errors must return to Tk
                result = "INCOMPLETE\n" + str(exc)
            results.put(result)

        threading.Thread(target=work, daemon=True).start()
        self.win.after(70, self.poll)

    def poll(self):
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            self.win.after(70, self.poll)
            return
        self.busy = False
        for b in self.actions:
            b.configure(state="normal")
        self.status.configure(text=result.splitlines()[0])
        self.write(result)
