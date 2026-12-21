"""Local diagnostics with immutable export snapshots for the HOM desktop."""

from __future__ import annotations

import hashlib
import os
import platform
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Optional

from hijaiyyah.core.guards import compute_rho, compute_U, guard_check
from hijaiyyah.core.master_table import MasterTable
from hijaiyyah.core.rom import pack_rom, rom_sha256
from hijaiyyah.gui.theme import THEME
from hijaiyyah.gui.widgets import OutputWriter, make_text
from hijaiyyah.integrity.author_sig import (
    AUTHOR_KEY_ALGORITHM,
    AUTHOR_KEY_SHA256,
    verify_author_signature,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

# ── Release metadata ─────────────────────────────────────────────

RELEASE_ID = "HM-28-v1.0-HC18D-B84D025"
RELEASE_VERSION = "1.2.0"
RELEASE_DATE = "2026"
AUTHOR_NAME = "Maulana Amratulloh"
AUTHOR_KEY_ID = "MA-SIG"
LAB_NAME = "Hijaiyyah Mathematical Computing Laboratory (HMCL)"
LEGAL_ENTITY = "Amratulloh International Academy Foundation"
COPYRIGHT = f"© {RELEASE_DATE} {LAB_NAME}"
LICENSE_TYPE = "Proprietary Software License — All Rights Reserved"
PATENT_DOC = "release/HL-18E-v1.0/PATENT_RELEASE.md"
AUTHOR_PUBKEY_DOC = "release/HL-18E-v1.0/MA-SIG.pub.pem"
AUTHOR_SIG_DOC = "release/HL-18E-v1.0/RELEASE_SEAL.txt.sig"
IDENTITY_TITLE = "AUTHORSHIP & INTELLECTUAL PROPERTY"


def identity_lines(sig_status: str = "not checked") -> list[str]:
    """Project credits, separate from the measured check results."""
    key_line = f"{AUTHOR_KEY_ID} · {AUTHOR_KEY_ALGORITHM} ({sig_status})"
    if sig_status in ("VERIFIED", "FAILED"):
        key_line = f"{AUTHOR_KEY_ID} · {AUTHOR_KEY_ALGORITHM} {sig_status}"
    return [
        IDENTITY_TITLE,
        f"Author & Designer     {AUTHOR_NAME}",
        f"Laboratory            {LAB_NAME}",
        f"Legal Entity          {LEGAL_ENTITY}",
        f"Software License      {LICENSE_TYPE}",
        f"Software Copyright    {COPYRIGHT}",
        "Patent Declaration    Master Table MH-28-v.1.0-HC18D · March 2026",
        f"Reference             {PATENT_DOC}",
        "Patent Number         Not specified in the declaration",
        f"Author Key ID         {key_line}",
        f"Author Key SHA-256    {AUTHOR_KEY_SHA256}",
        f"Author Public Key     {AUTHOR_PUBKEY_DOC}",
        f"Detached Signature    {AUTHOR_SIG_DOC}",
        "",
    ]


# Reference data from the HM-28 seal and the December 2026 local evidence.
DATASET_SHA = "f82d385917ffe32ae2b5711409b1341e90934c52172ae9d0fa68888e3b9c51c8"
ROM_SHA = "ac60add65c3c0526a20cec6f8be79dbdfa358793bbb9e5a32b56c708d6fc5614"
RHO = [0, 2, 2, 2, 3, 3, 3, 0, 0, 0, 0, 2, 2, 2, 2, 0, 0, 2, 2, 1, 2, 2, 1, 0, 2, 0, 0, 2]
LEAN_SHA = "3caab0bf7eed4d1a6cd08a4b32a7c8ed868f40ce7c271a36d45e04ce3671c74f"
LOADER_SHA = "087e3023631b3344051222e3eff9e8bbf3c25235b15c835c7c479210a5a5f053"
CORE_SHA = "6e54eeab88636fbf87c96e1d644870fcd34fca60e029ac1ab783a445f37b9a0f"
WRAPPER_SHA = "4d3a688ba49cc174dddc54b9f4b6f3600b8e404490b7d3778b63fce067f027ec"
SAMPLE_SHA = {
    "01_hello_world.hij": "515f2aa99f7731a509ab7169fc32ed5242ed84b75707ff9f2771862925890f48",
    "02_calculator.hij": "65dd2462ab055287baee53037c99634dd989cdf510c0821557d6948f39a5a336",
    "03_factorial.hij": "fd0010b84f827f5c602276704cb28bd0f8af81cc742315fb223ca62640bf1553",
    "04_fibonacci.hij": "30a003288ac8bbc3b874251ee8021808eab5007bb6f250d0e5c592503e4423df",
    "05_nested_branching.hij": "6148ce0c93dc36c5c2d0d5f5d6b8eb9753be708d567be466ea8ad8c72ce67750",
    "06_nested_loops.hij": "742a6f91bf301f569053af58481bb181470d3145498b1c2aba2b6a2353ad73b5",
    "07_recursion.hij": "fd79330185c10e3f764963c91a0cff9cfbe2df9cb7225245784d13b7cdaa1c20",
    "08_sorting.hij": "7311e039a08ea5b89226bc793f405734bcec94e0be3c67578acba36bf81b0db0",
    "09_searching.hij": "b9d988ffeec49cb77cd7ab9d6f8bb331e6906c995a402a715b50352d8fac8553",
    "10_matrix_ops.hij": "c7b1dba0d21f705889089517ac0ba920ad332274911159ab4ee6cfa42492b637",
    "11_memory_management.hij": "5c28b5192bf26a4a4e1b610f66d0e905d05b46660b9d813805282c45fd31a313",
    "12_io_uart.hij": "928f0c31a7869bad55e1846f838ba508207968ce359ef390dc671b8533402fc3",
    "13_codex_ops.hij": "ed049d9d63823d97f1c4e5fdf71f010ed833ef1e0cfa47ab4a808286357030ed",
    "14_geometric_ops.hij": "0ecd6e68340d166c21c27af5d0fa628b31d75fdfe771880ce411cfde8ed144e4",
    "15_all_28_letters.hij": "1da1d25984bf3b6aacf435da1cb254f966c5a79c4ff072fa4de4640e85c3554c",
    "16_minsky_universal.hij": "93036ea459c20018c7d62f6d65d2c950fbe7974b77733821ae3efd5c68c344ab",
}


class ReleaseTabEN:
    """100% English Release & Diagnostics formal dashboard."""

    def __init__(
        self,
        notebook: ttk.Notebook,
        table: MasterTable,
        root: tk.Tk,
    ) -> None:
        self._table = table
        self._root = root
        self._tab = ttk.Frame(notebook)
        notebook.add(self._tab, text="  ⚖ Release & Diagnostics  ")

        self._text: Optional[tk.Text] = None
        self._out: Optional[OutputWriter] = None
        self._summary = "NOT CHECKED"
        self._sig_status = "not checked"
        self._snapshot: Optional[str] = None
        self._status_var = tk.StringVar(value=self._summary)

        self._build()

    def _build(self) -> None:
        toolbar = ttk.Frame(self._tab)
        toolbar.pack(fill=tk.X, padx=8, pady=5)

        ttk.Button(
            toolbar,
            text="Run checks",
            command=self._verify_release,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar,
            text="Report",
            command=self._show_certificate,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar,
            text="Manifest",
            command=self._show_manifest,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar,
            text="Citation",
            command=self._show_citation,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar,
            text="Architecture",
            command=self._show_architecture,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar,
            text="Export report",
            command=self._export_certificate,
        ).pack(side=tk.LEFT, padx=2)

        ttk.Label(
            toolbar,
            textvariable=self._status_var,
            foreground=THEME.dim_fg,
        ).pack(side=tk.RIGHT, padx=5)

        self._text, _ = make_text(self._tab, font=("Consolas", 11), wrap=tk.NONE)
        self._text.configure(padx=18, pady=15, wrap="word")
        self._out = OutputWriter(self._text)
        self._out.add_tags(
            {
                "title": {"foreground": THEME.hijaiyyah_fg, "font": ("Consolas", 14, "bold")},
                "section": {"foreground": THEME.hijaiyyah_fg, "font": ("Consolas", 12, "bold")},
                "sub": {"foreground": "#74b9ff", "font": ("Consolas", 11, "bold")},
                "value": {"foreground": THEME.number_fg},
                "formula": {"foreground": THEME.hijaiyyah_fg, "font": ("Consolas", 11, "bold")},
                "pass": {"foreground": THEME.success, "font": ("Consolas", 11, "bold")},
                "fail": {"foreground": THEME.error, "font": ("Consolas", 11, "bold")},
                "dim": {"foreground": THEME.dim_fg},
                "warn": {"foreground": THEME.warning},
                "field": {"foreground": "#ffeaa7"},
                "copy": {"foreground": "#dfe6e9", "font": ("Consolas", 10)},
                "border": {"foreground": "#636e72"},
                "seal": {"foreground": "#00cec9", "font": ("Consolas", 11, "bold")},
            }
        )

        self._show_certificate()

    def _scroll_top(self) -> None:
        if self._text is not None:
            self._text.see("1.0")

    # ══════════════════════════════════════════════════════════════
    #  FULL CERTIFICATE
    # ══════════════════════════════════════════════════════════════

    def _report(self) -> str:
        if self._snapshot is not None:
            return self._snapshot
        return (
            f"HOM   /   {RELEASE_ID}   /   v{RELEASE_VERSION}\n\nNOT CHECKED\n\n"
            + "\n".join(identity_lines(getattr(self, "_sig_status", "not checked")))
            + "\n"
            + "Run local checks to inspect this installation and verify the Ed25519 MA-SIG seal.\n"
            "No live FPGA board test or Lean proof execution is performed."
        )

    def _show_certificate(self) -> None:
        self._out.clear()
        for line in self._report().splitlines():
            tag = "copy"
            if line.startswith(("FAIL", "INCOMPLETE")):
                tag = "fail"
            elif line.startswith(("PASS", "CHECKS PASSED")):
                tag = "pass"
            elif line.startswith(("NOT CHECKED", "ARCHIVE", "WARNING")):
                tag = "warn"
            elif line == IDENTITY_TITLE:
                tag = "section"
            elif line.startswith("Author & Designer"):
                tag = "field"
            elif line.startswith("Author Key ID") and "VERIFIED" in line:
                tag = "pass"
            elif line.startswith("Author Key ID") and "FAILED" in line:
                tag = "fail"
            elif line.startswith("Author Key SHA-256"):
                tag = "seal"
            elif line.startswith("HOM"):
                tag = "title"
            self._out.writeln(line, tag)
        self._status_var.set(self._summary)
        self._scroll_top()

    def _verify_release(self) -> None:
        self._status_var.set("Checking…")
        self._root.update_idletasks()
        self._snapshot = None
        self._summary = "INCOMPLETE"
        try:
            self._snapshot = self._collect()
        except Exception as exc:
            self._snapshot = "\n".join(["INCOMPLETE", f"FAIL  {exc}", "", *identity_lines()])
        self._show_certificate()

    def _collect(self) -> str:
        timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
        entries = list(self._table.all_entries())
        checks = []

        def check(name, fn):
            try:
                ok, detail = fn()
            except Exception as exc:
                ok, detail = False, str(exc)
            checks.append((ok, name, detail))

        def dataset():
            actual = self._table.compute_sha256()
            return actual == DATASET_SHA, actual

        def letters():
            from hijaiyyah.lisan.alphabet import ALPHABET_28

            chars = [e.char.replace("ـ", "") for e in entries]
            return chars == list(ALPHABET_28), " ".join(chars)

        def turning():
            totals = (
                sum(e.vector[0] for e in entries),
                sum(compute_U(e) for e in entries),
                sum(compute_rho(e) for e in entries),
            )
            return totals == (
                89,
                52,
                37,
            ), f"Turning, U and residue = {totals}, expected (89, 52, 37)"

        def residues():
            values = [compute_rho(e) for e in entries]
            return values == RHO, f"{values}"

        check("Dataset SHA-256", dataset)
        check(
            "Row indices",
            lambda: ([e.index for e in entries] == list(range(1, 29)), f"{len(entries)} rows"),
        )
        check(
            "Vector width",
            lambda: (
                bool(entries) and all(len(e.vector) == 18 for e in entries),
                "Expected 18 per letter",
            ),
        )
        check("ROM reference", self._verify_rom)
        check(
            "Structural guards",
            lambda: (bool(entries) and all(guard_check(e) for e in entries), "G1–G4"),
        )
        check(
            "Distinct vectors",
            lambda: (len({tuple(e.vector) for e in entries}) == 28, "Expected 28"),
        )
        check("Turning reference", turning)
        check("Residues by letter", residues)
        check("Alphabet order", letters)
        check(
            "Lean source digest",
            lambda: self._file_check("bahasa-hijaiyyah/hasil/formal/Simulation.lean", LEAN_SHA),
        )
        check(
            "PRINT32 loader digest",
            lambda: self._file_check("bahasa-hijaiyyah/fpga/hcpu_loader_print32.fs", LOADER_SHA),
        )
        check("HCPU source digest", self._verify_hcpu_print32)
        check("Gowin wrapper digest", self._verify_gowin_stamp)
        check("16 sample programs", self._verify_lisan_examples)
        check("Minsky evaluator and HVM", self._verify_minsky_live)
        check("Author signature (MA-SIG)", self._verify_author_sig)

        sig_ok = checks[-1][0]
        self._sig_status = "VERIFIED" if sig_ok else "FAILED"
        passed = sum(int(ok) for ok, _, _ in checks)
        metadata_ok = all(
            field.strip()
            for field in [
                AUTHOR_NAME,
                AUTHOR_KEY_ID,
                RELEASE_ID,
                LAB_NAME,
                LEGAL_ENTITY,
                LICENSE_TYPE,
            ]
        )
        status = "CHECKS PASSED" if metadata_ok and passed == len(checks) else "INCOMPLETE"
        self._summary = f"{status} ({passed}/{len(checks)})"
        sig_note = (
            "Author signature verified via RFC 8032 Ed25519 against "
            f"{AUTHOR_PUBKEY_DOC}."
            if sig_ok
            else "Author signature verification FAILED. Do not treat this copy as authentic."
        )
        lines = [
            f"HOM   /   {RELEASE_ID}   /   v{RELEASE_VERSION}",
            "",
            self._summary,
            timestamp,
            f"Project   {REPO_ROOT}",
            "",
            *identity_lines(self._sig_status),
            "Local measurements only. No live board or Lean execution.",
            "Reference digests compare file contents with the local baseline.",
            sig_note,
            "",
        ]
        if not metadata_ok:
            lines.append("WARNING  Incomplete attribution or release metadata.")
        for ok, name, detail in checks:
            lines.extend([f"{'PASS' if ok else 'FAIL'}   {name}", f"       {detail}"])
        lines.extend(
            [
                "",
                "ARCHIVE   /   20–21 December 2026",
                "Tang Nano 20K, 27 MHz. Static timing estimate 29.86 MHz.",
                "27 initial and 19 CLI captures across 19 distinct programs.",
                "Evidence   bahasa-hijaiyyah/hasil/README.md",
            ]
        )
        return "\n".join(lines)

    @staticmethod
    def _file_check(path, expected):
        actual = hashlib.sha256((REPO_ROOT / path).read_bytes()).hexdigest()
        return actual == expected, f"{path}\n       SHA-256   {actual}"

    def _verify_hcpu_print32(self):
        return self._file_check("rtl/hcpu_top.v", CORE_SHA)

    def _verify_gowin_stamp(self):
        return self._file_check("rtl/fpga/gowin/hcpu_gowin_top.v", WRAPPER_SHA)

    def _verify_rom(self):
        rom = pack_rom([list(e.vector) for e in self._table.all_entries()])
        digest = rom_sha256(rom)
        return len(rom) == 252 and digest == ROM_SHA, f"{len(rom)} bytes   {digest}"

    def _verify_author_sig(self):
        res = verify_author_signature(REPO_ROOT, table=self._table)
        return res.ok, res.detail

    def _verify_lisan_examples(self):
        from hijaiyyah.lisan.parser import parse_program

        folder = REPO_ROOT / "bahasa-hijaiyyah/examples"
        names = {p.name for p in folder.glob("*.hij")}
        if names != set(SAMPLE_SHA):
            return False, "Unexpected sample file set"
        for name, digest in SAMPLE_SHA.items():
            raw = (folder / name).read_bytes()
            if not raw or hashlib.sha256(raw).hexdigest() != digest:
                return False, f"Source changed   {name}"
            parse_program(raw.decode(), strict_no_whitespace=True)
        return True, "16 matching digests and strict parses"

    def _verify_minsky_live(self):
        from hijaiyyah.lisan.pipeline import run_full_chain

        p = REPO_ROOT / "bahasa-hijaiyyah/examples/16_minsky_universal.hij"
        res = run_full_chain(
            p.read_text(encoding="utf-8"), with_rtl=False, strict_no_whitespace=True
        )
        ok = all(
            e.halted and not e.error and e.prints == [12, 36] for e in (res.evaluator, res.hvm)
        )
        return (
            ok
            and res.evaluator.uart_hex == res.hvm.uart_hex
            and res.hpg1_raw_ok
            and res.hpg1_overlay_ok,
            (f"Evaluator {res.evaluator.prints}   HVM {res.hvm.prints}   expected [12, 36]"),
        )

    def _show_manifest(self) -> None:
        if self._out is None:
            return

        self._out.clear()
        sha = self._table.compute_sha256()

        self._out.writeln("BUILD MANIFEST — HM-28-v1.0-HC18D", "title")
        self._out.writeln("═" * 64)
        self._out.writeln()

        for line in identity_lines(getattr(self, "_sig_status", "not checked")):
            self._out.writeln(line, "section" if line == IDENTITY_TITLE else "copy")

        self._out.writeln("  SYSTEM ENVIRONMENT", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln(f"  Python:      {sys.version.split()[0]}", "value")
        self._out.writeln(f"  Platform:    {platform.platform()}", "value")
        self._out.writeln(f"  Machine:     {platform.machine()}", "value")
        self._out.writeln(f"  Working Dir: {os.getcwd()}", "dim")
        self._out.writeln()

        self._out.writeln("  DATASET MANIFEST", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln("  File:         HM-28-v1.0-HC18D (in-memory)", "value")
        self._out.writeln(f"  Letters:      {len(self._table.all_entries())}", "value")
        self._out.writeln(f"  Dimensions:   {len(self._table.all_entries()[0].vector)}", "value")
        size = sum(len(e.vector) for e in self._table.all_entries())
        self._out.writeln(f"  Total values: {size} integers", "value")
        self._out.writeln("  ROM size:     252 bytes", "value")
        self._out.writeln(f"  SHA-256:      {sha}", "seal")
        self._out.writeln()

        entries = self._table.all_entries()
        total_theta = sum(e.vector[0] for e in entries)
        total_u = sum(compute_U(list(e.vector)) for e in entries)
        total_rho = sum(compute_rho(e) for e in entries)

        self._out.writeln("  GLOBAL STATISTICS", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln(f"  Σ Θ̂ = {total_theta}", "value")
        self._out.writeln(f"  Σ U  = {total_u}", "value")
        self._out.writeln(f"  Σ ρ  = {total_rho}", "value")
        self._out.writeln(f"  Σ Θ̂ = Σ U + Σ ρ: {total_theta} = {total_u} + {total_rho}", "value")
        self._out.writeln()

        self._out.writeln("  MODULE REGISTRY", "section")
        self._out.writeln("  " + "─" * 48, "dim")

        modules = [
            ("hijaiyyah.core", "Core types and sealed Master Table"),
            ("hijaiyyah.algebra", "Vectorial Metrics (Five Operational Fields)"),
            ("hijaiyyah.language", "HC v1.0 lexer, parser, and evaluator"),
            ("hijaiyyah.cells", ".hcell / CellIR / HPG1 v2"),
            ("hijaiyyah.lisan", "100% 28-Letter Hijaiyyah Language + Minsky"),
            ("hijaiyyah.hisa", "H-ISA instruction set (105 opcodes)"),
            ("hijaiyyah.vm", "4-B' Control-flow verifier & HVM"),
            ("hijaiyyah.hisab", "HISAB protocol (HPACK/HCRC)"),
            ("hijaiyyah.skeleton", "CSGI canonical skeleton pipeline"),
            ("hijaiyyah.integrity", "Formal verification and audit engine"),
            ("hijaiyyah.theorems", "13 formal theorem tests"),
            ("hijaiyyah.crypto", "Hardware guards + Ka'bah HMAC-SHA256"),
            ("hijaiyyah.nui", "NUI RTL function & board parity models"),
            ("hijaiyyah.net", "HC18DC canonical data exchange"),
            ("hom_en", "HOM v1.2.0 Desktop GUI — English Edition"),
        ]

        for mod_name, desc in modules:
            try:
                __import__(mod_name)
                status = "✓"
                tag = "pass"
            except ImportError:
                status = "✗"
                tag = "fail"
            self._out.writeln(f"  {status} {mod_name:<24s} {desc}", tag)

        self._out.writeln()
        self._out.writeln("  ARCHIVE   /   Tang Nano 20K   /   20–21 December 2026", "section")
        self._out.writeln("  " + "─" * 58, "dim")
        self._out.writeln("  Target Device : GW2AR-LV18QN88C8/I7 (GW2A-18C · 27 MHz)", "value")
        self._out.writeln("  Core Profile  : PRINT32 double-dabble BCD (rtl/hcpu_top.v)", "seal")
        self._out.writeln(
            "  Routing report: 17,479 LUT4 · 5,093 DFF · 18 BSRAM",
            "value",
        )
        self._out.writeln("  Timing Fmax   : 29.86 MHz PASS @ 27.00 MHz (+3.55 ns slack)", "pass")
        self._out.writeln("  Board Parity  : 19 programs, 27 initial and 19 CLI captures", "pass")
        self._out.writeln()

        self._status_var.set(self._summary)
        self._scroll_top()

    # ══════════════════════════════════════════════════════════════
    #  CITATION INFORMATION
    # ══════════════════════════════════════════════════════════════

    def _show_citation(self) -> None:
        if self._out is None:
            return

        self._out.clear()
        self._out.writeln("CITATION INFORMATION", "title")
        self._out.writeln("═" * 64)
        self._out.writeln()

        for line in identity_lines(getattr(self, "_sig_status", "not checked")):
            self._out.writeln(line, "section" if line == IDENTITY_TITLE else "copy")

        self._out.writeln("  HOW TO CITE THIS WORK", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln()

        self._out.writeln("  Primary Reference:", "sub")
        self._out.writeln()
        self._out.writeln(
            f'  {AUTHOR_NAME}. "Hijaiyyah Mathematics: Formal Foundations,',
            "copy",
        )
        self._out.writeln(
            '  Five Operational Fields, and Photonic Integration."',
            "copy",
        )
        self._out.writeln(f"  Release {RELEASE_ID}, {RELEASE_DATE}.", "copy")
        self._out.writeln()

        self._out.writeln("  BibTeX:", "sub")
        self._out.writeln()
        self._out.writeln("  @book{hijaiyyah_mathematics_2026,", "copy")
        self._out.writeln(f"    author    = {{{AUTHOR_NAME}}},", "copy")
        self._out.writeln("    title     = {Hijaiyyah Mathematics: Formal Foundations,", "copy")
        self._out.writeln(
            "                 Five Operational Fields, and Photonic Integration},", "copy"
        )
        self._out.writeln(f"    year      = {{{RELEASE_DATE}}},", "copy")
        self._out.writeln(f"    note      = {{Release {RELEASE_ID}}},", "copy")
        self._out.writeln("    publisher = {HMCL},", "copy")
        self._out.writeln("  }", "copy")
        self._out.writeln()

        self._out.writeln("  Dataset Citation:", "sub")
        self._out.writeln()
        self._out.writeln(
            f'  {AUTHOR_NAME}. "Master Table HM-28-v1.0-HC18D: 28-Letter',
            "copy",
        )
        self._out.writeln(
            f'  18-Dimensional Hijaiyyah Codex Dataset." {RELEASE_DATE}.',
            "copy",
        )
        self._out.writeln(f"  SHA-256: {self._table.compute_sha256()[:32]}...", "copy")
        self._out.writeln()

        self._out.writeln("  RELATED PUBLICATIONS", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln()
        self._out.writeln("  1. Origin Protocol: Historical Provenance and Domain", "dim")
        self._out.writeln("     Justification for Multi-Dimensional Geometric", "dim")
        self._out.writeln("     Encoding of Hijaiyyah Letterforms.", "dim")
        self._out.writeln()
        self._out.writeln("  2. Statement of Vision: The Hybit as a Complementary", "dim")
        self._out.writeln("     Computational Paradigm.", "dim")
        self._out.writeln()
        self._out.writeln("  3. HC & Lisan Language Specifications: Pure 28-Letter", "dim")
        self._out.writeln("     Hybit-Native Programming Languages.", "dim")
        self._out.writeln()

        self._status_var.set(self._summary)
        self._scroll_top()

    # ══════════════════════════════════════════════════════════════
    #  ARCHITECTURE OVERVIEW
    # ══════════════════════════════════════════════════════════════

    def _show_architecture(self) -> None:
        if self._out is None:
            return

        self._out.clear()
        self._out.writeln("SYSTEM ARCHITECTURE — HIJAIYYAH MATHEMATICS", "title")
        self._out.writeln("═" * 64)
        self._out.writeln()

        self._out.writeln("  TECHNOLOGY STACK (L0–L7)", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln()
        self._out.writeln("  ┌────────────────────────────────────────────────────────┐", "border")
        self._out.writeln("  │  L7  HC18DC / HFS — Exchange & SDIO Card Persistence   │", "pass")
        self._out.writeln("  │  L6  HGSS / Ka'bah — 6 Hardware Guards + HMAC-SHA256   │", "pass")
        self._out.writeln("  │  L5  HVM / HCVM — Virtual Machine (4-Way Parity)       │", "pass")
        self._out.writeln("  │  L4  HCPU — Tang Nano 20K FPGA (PRINT32 · 29.86 MHz)   │", "seal")
        self._out.writeln("  │  L3  CMM-18C / NUI — Machine Model & RTL Audit (186)   │", "value")
        self._out.writeln("  │  L2  H-ISA — 105 Opcodes (28 Native 0xE0–0xFB)         │", "pass")
        self._out.writeln("  │  L1  28-Letter Lang (Lisan) / HC / .hcell / HPG1 v2    │", "pass")
        self._out.writeln("  │  L0  CSGI + Master Table HM-28 — Sealed Foundation     │", "pass")
        self._out.writeln("  ├────────────────────────────────────────────────────────┤", "border")
        self._out.writeln("  │  ⊥ HISAB — Auditable Bridging (HPACK / HCRC in RTL)    │", "seal")
        self._out.writeln("  └────────────────────────────────────────────────────────┘", "border")
        self._out.writeln()

        self._out.writeln("  DATA FLOW   /   ARCHITECTURE", "section")
        self._out.writeln("  " + "─" * 58, "dim")
        self._out.writeln()
        self._out.writeln(
            "  KFGQPC Rasm → Skeleton → CSGI Graph → Master Table (v₁₈ ∈ ℕ₀¹⁸)", "value"
        )
        self._out.writeln("       ↓", "dim")
        self._out.writeln(
            "  28-Letter Source (.hij) / HC / .hcell → Lexer → Parser → Semantic", "value"
        )
        self._out.writeln("       ↓", "dim")
        self._out.writeln("  CellIRGraph → H-ISA Compiler → 4-B' Overlay → HPG1 v2", "value")
        self._out.writeln("       ↓                              ↓", "dim")
        self._out.writeln(
            "  Evaluator & HVM   ════ 4-WAY ════→  HCPU RTL (PRINT32) → Tang Nano 20K", "pass"
        )
        self._out.writeln()

        self._out.writeln("  FIVE MATHEMATICAL FIELDS (Part II)", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln()
        self._out.writeln("  ┌───────────────┬───────────────────────────────────┐", "border")
        self._out.writeln("  │ Field         │ Core Question                     │", "field")
        self._out.writeln("  ├───────────────┼───────────────────────────────────┤", "border")
        self._out.writeln("  │ Vectronometry │ What is it made of?               │", "value")
        self._out.writeln("  │ Differential  │ How does it differ?               │", "value")
        self._out.writeln("  │ Integral      │ What is the total?                │", "value")
        self._out.writeln("  │ Geometry      │ How far apart?                    │", "value")
        self._out.writeln("  │ Exomatrix     │ Is it structurally consistent?    │", "value")
        self._out.writeln("  └───────────────┴───────────────────────────────────┘", "border")
        self._out.writeln()

        self._out.writeln("  HYBIT CONCEPT", "section")
        self._out.writeln("  " + "─" * 48, "dim")
        self._out.writeln()
        self._out.writeln(
            "  Hybit = Hijaiyyah Hyperdimensional Bit Integration Technology", "value"
        )
        self._out.writeln(
            "  v₁₈(h) ∈ ℕ₀¹⁸ — 18D integer vector with 4 structural guards", "formula"
        )
        self._out.writeln()
        self._out.writeln("  ┌────────┬────────────────┬────────────────────────┐", "border")
        self._out.writeln("  │ Unit   │ State Space    │ Self-Verification      │", "field")
        self._out.writeln("  ├────────┼────────────────┼────────────────────────┤", "border")
        self._out.writeln("  │ bit    │ {0, 1}         │ None                   │", "dim")
        self._out.writeln("  │ qubit  │ ℂ²             │ Partial (normalization)│", "dim")
        self._out.writeln("  │ hybit  │ ℕ₀¹⁸           │ Full (4 guards, O(1))  │", "pass")
        self._out.writeln("  └────────┴────────────────┴────────────────────────┘", "border")
        self._out.writeln()

        self._status_var.set(self._summary)
        self._scroll_top()

    # ══════════════════════════════════════════════════════════════
    #  EXPORT
    # ══════════════════════════════════════════════════════════════

    def _export_certificate(self) -> None:
        if self._text is None:
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[
                ("Text Files", "*.txt"),
                ("All Files", "*.*"),
            ],
            title="Export local diagnostics",
            initialfile=f"HOM_REPORT_{RELEASE_ID}.txt",
        )
        if path:
            try:
                Path(path).write_bytes((self._report() + "\n").encode("utf8"))
                self._status_var.set(self._summary + "   •   Exported")
            except OSError as exc:
                from tkinter import messagebox

                messagebox.showerror("Export failed", str(exc), parent=self._root)
