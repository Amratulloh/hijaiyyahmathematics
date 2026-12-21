"""
Tab: 28-LETTER HIJAIYYAH LANGUAGE (LISAN) — English Edition
===========================================================
100% English Tkinter workbench inside HOM GUI (English Edition) for the
pure 28-letter Hijaiyyah programming language (`bahasa-hijaiyyah` /
`hijaiyyah.lisan`):
  - Live Stage 0 Purity Firewall (28 canonical letters only)
  - 17 built-in pure 28-letter programs (16 canonical + UTF-8 بسم demo)
  - Virtual 28-letter canonical keyboard (Base-28 0-27 & opcodes 0xE0-0xFB)
  - Quick Base-28 numeral & UTF-8 Arabic string encoder
  - Live execution across Evaluator, HVM, HCPU RTL (3-way parity), and Abstract ℤ
  - Interactive 2-Counter Minsky Machine Lab & Formal Turing-Completeness Proof
  - Complete Token/CellIR, H-ISA/HPG1 v2, 99-Tag Dictionary, 6-Module Stdlib, and Guide
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple

from hijaiyyah.gui.tabs.lisan import inspect_lisan_purity
from hijaiyyah.gui.theme import THEME
from hijaiyyah.gui.widgets import OutputWriter, make_text
from hijaiyyah.lisan.web_api import (
    build_catalog,
    encode_helper,
    execute_source,
    run_minsky_experiment,
)

from .execution import outcome

FAMILY_EN: Dict[str, str] = {
    "ن": "Literals & Identifiers",
    "ص": "Structure & Declarations",
    "ط": "Type Specifiers",
    "ف": "Control Flow & Statements",
    "ح": "Arithmetic & Bitwise",
    "ق": "Comparison & Logic",
    "م": "Refs, Memory & UART I/O",
    "ك": "18D Codex & Geometry",
}

EXAMPLE_META_EN: Dict[str, Tuple[str, str, str]] = {
    "01_hello_world.hij": (
        "01 · Hello World & Word بسم",
        "Basics & I/O",
        (
            "Prints 'HELLO HIJAIYYAH!' via EMITS and the 14D squared norm "
            "of canonical word بسم (= 112)."
        ),
    ),
    "02_calculator.hij": (
        "02 · Arithmetic & Bitwise Calculator",
        "Full Operators",
        (
            "Tests +, -, *, /, %, negation (-8 = 4294967288), bitwise "
            "(&, |, ^, <<, >>), and signed compare."
        ),
    ),
    "03_factorial.hij": (
        "03 · Factorial (Iterative & Recursive)",
        "Functions & Loops",
        "Computes 0!, 1!, 5! (= 120), and 10! (= 3,628,800) using functions and loops.",
    ),
    "04_fibonacci.hij": (
        "04 · Fibonacci Sequence (13 Terms)",
        "Loops",
        "Generates the first 13 Fibonacci numbers (0..144) deterministically.",
    ),
    "05_nested_branching.hij": (
        "05 · Nested Branching & Boolean Logic",
        "Control Flow",
        "Tests explicit dual-block IF/ELSE (dangling-else free) with AND, OR, NOT operators.",
    ),
    "06_nested_loops.hij": (
        "06 · Nested Loops, BREAK & CONTINUE",
        "Control Flow",
        "Nested FOR and WHILE loops with BREAK (فد) and CONTINUE (فذ) yielding 48.",
    ),
    "07_recursion.hij": (
        "07 · Deep Recursion (Depth 41 > RA_DEPTH=32)",
        "RAM Call Frames",
        (
            "Recursive factorial, Fibonacci, Euclid GCD, and depth-41 sum "
            "via RAM call frames (FP=R14)."
        ),
    ),
    "08_sorting.hij": (
        "08 · Bubble Sort (Stdlib صفف)",
        "Arrays & Stdlib",
        (
            "Imports stdlib array.hij (صفف) and sorts 8 elements in-place "
            "to [1, 3, 7, 12, 19, 42, 55, 88]."
        ),
    ),
    "09_searching.hij": (
        "09 · Linear & Binary Search (Stdlib صفف)",
        "Algorithms & Stdlib",
        "Tests linear and binary search including the not-found sentinel (-1 = 4294967295).",
    ),
    "10_matrix_ops.hij": (
        "10 · Dynamic M×N Matrix Ops (Stdlib مصف)",
        "Matrices & Stdlib",
        (
            "Dynamic matrix addition and multiplication reading [rows, cols] "
            "headers directly from RAM."
        ),
    ),
    "11_memory_management.hij": (
        "11 · Memory, Structs, Stack & Heap",
        "Memory & Structs",
        (
            "Tests ADDR_OF (&), LOAD/STORE, stack PUSH/POP, heap ALLOC/FREE, "
            "Hybit structs, and TRY/THROW."
        ),
    ),
    "12_io_uart.hij": (
        "12 · Live UART RX → TX Communication",
        "I/O & UART",
        "Reads incoming UART RX byte (default 'H' = 72), prints 'RX:H\\n' plus 72 and 73.",
    ),
    "13_codex_ops.hij": (
        "13 · 18D Codex, HMCL A1 Guard, HPACK & HCRC",
        "Codex & Guards",
        (
            "Tests HCADD, CEQ, CGET(ك, H*=1), HPACK (words 0..2), HCRC (2586908108), "
            "and TRY/CATCH ERR_GUARD=5."
        ),
    ),
    "14_geometric_ops.hij": (
        "14 · Geometric Metrics & Polarization Identity",
        "Part II Geometry",
        "Computes Θ̂, U, ρ, Θ₄, ‖v‖², d₂², ⟨a,b⟩₁₄, and verifies the polarization identity == 0.",
    ),
    "15_all_28_letters.hij": (
        "15 · All 28 Canonical Letters (HM-28)",
        "Master Table 28×18",
        (
            "Integrates all 28 letters ا..ي via dynamic HLOAD: ΣΘ̂=89, ΣU=52, "
            "Σ‖v‖²=480, 28/28 guards, ΣH*=1."
        ),
    ),
    "16_minsky_universal.hij": (
        "16 · 2-Counter Minsky Machine (Turing-Completeness)",
        "Universal Computing",
        (
            "100% 28-letter universal Minsky interpreter (منس): Prog A 7+5=12 & "
            "Prog B 9→18→36. Verified 4-way on Tang Nano 20K!"
        ),
    ),
    "demo_bism_utf8.hij": (
        "17 · UTF-8 Arabic Text Demo (بسم)",
        "UTF-8 & EMITS",
        (
            "Pure 22-letter Hijaiyyah source emitting 6 UTF-8 bytes "
            "(d8 a8 d8 b3 d9 85) = 'بسم' via EMITS. Enable UTF-8 toggle!"
        ),
    ),
}

STDLIB_EN: Dict[str, Tuple[str, str]] = {
    "math.hij": (
        "Math (حسبب)",
        "Absolute value, min, max, integer power, and Euclid GCD.",
    ),
    "array.hij": (
        "Arrays & Algorithms (صفف)",
        "Array sum, linear search, binary search, and in-place Bubble Sort.",
    ),
    "matrix.hij": (
        "Dynamic M×N Matrices (مصف)",
        "Matrix addition & multiplication reading [rows, cols] headers from RAM.",
    ),
    "memory.hij": (
        "Memory Utilities (ذكر)",
        "Block memory copy (memcpy) and fill (memset) via LOAD/STORE.",
    ),
    "io.hij": (
        "UART I/O (دخل)",
        "Character read/write and UART RX status wrappers.",
    ),
    "codex.hij": (
        "Codex & Guards (قدس)",
        "18D Hybit monoid addition and canonical guard check wrappers.",
    ),
}

TAG_DESC_EN: Dict[str, str] = {
    "IDENT": "Identifier over 27 non-Alif letters (ب..ي) terminated by ا",
    "NUM_POS": "Non-negative base-28 numeral (نب + length + digits)",
    "NUM_NEG": "Negative base-28 numeral (نت + length + digits)",
    "BOOL_TRUE": "Boolean constant true (1)",
    "BOOL_FALSE": "Boolean constant false (0)",
    "STRING": "2-digit base-28 string literal terminated by اا",
    "HYBIT_LETTER": "Single canonical letter Hybit literal (native opcode 0xE0..0xFB)",
    "HYBIT_WORD": "Multi-letter Hybit word literal (1..28 letters, native monoid sum)",
    "PROG_BEGIN": "Program start delimiter",
    "PROG_END": "Program end delimiter",
    "BLOCK_BEGIN": "Statement block open delimiter",
    "BLOCK_END": "Statement block close delimiter",
    "IMPORT": "Import standard library or local module",
    "CONST_DECL": "Immutable constant declaration",
    "VAR_DECL": "Global or local variable declaration",
    "ARRAY_DECL": "Typed 1D array declaration",
    "MATRIX_DECL": "Typed 2D matrix declaration [rows × cols]",
    "STRUCT_DEF": "Composite struct type definition",
    "FN_DEF": "Typed function definition with parameters",
    "TYPE_VOID": "Void type",
    "TYPE_INT": "Integer type (32-bit hardware / unbounded ℤ abstract)",
    "TYPE_BOOL": "Boolean type (0/1)",
    "TYPE_STR": "Null-terminated RAM string pointer type",
    "TYPE_HYBIT": "18-dimensional Hybit vector type",
    "TYPE_PTR": "Word memory address pointer type",
    "TYPE_STRUCT": "Named struct type",
    "ASSIGN": "Variable assignment",
    "INDEX_ASSIGN": "Array element assignment a[i] = v",
    "MAT_ASSIGN": "Matrix element assignment M[r][c] = v",
    "FIELD_ASSIGN": "Struct field assignment s.f = v",
    "IF": "Conditional branch with two explicit blocks (THEN & ELSE)",
    "WHILE": "While loop",
    "FOR": "Counted for loop (var, start, end, step)",
    "BREAK": "Exit innermost loop",
    "CONTINUE": "Skip to next iteration of innermost loop",
    "RETURN": "Return value from function",
    "RETURN_VOID": "Return from void function",
    "EXPR_STMT": "Expression statement (side effects)",
    "STORE_STMT": "Direct Data RAM word store",
    "PUSH_STMT": "Push word onto explicit user stack (0x800..0x8FF)",
    "FREE_STMT": "Free dynamically allocated heap block",
    "PRINT_INT": "Print 32-bit integer via PRINT (double-dabble BCD)",
    "PRINT_STR": "Print null-terminated string via EMITS",
    "UART_PUTC": "Transmit raw byte over UART TX",
    "TRY": "TRY/CATCH runtime error handler block",
    "THROW": "Throw runtime error code (1..8)",
    "HALT_STMT": "Explicit processor HALT",
    "ADD": "Addition (a + b)",
    "SUB": "Subtraction (a - b)",
    "MUL": "Multiplication (a * b)",
    "DIV": "Integer division (a / b, throws ERR_DIV_ZERO=1)",
    "MOD": "Integer modulo (a % b, throws ERR_DIV_ZERO=1)",
    "NEG": "Arithmetic negation (-a)",
    "BIT_AND": "Bitwise AND (a & b)",
    "BIT_OR": "Bitwise OR (a | b)",
    "BIT_XOR": "Bitwise XOR (a ^ b)",
    "BIT_NOT": "Bitwise NOT (~a)",
    "SHL": "Logical shift left (a << b)",
    "SHR": "Logical shift right (a >> b)",
    "EQ": "Equal (a == b)",
    "NE": "Not equal (a != b)",
    "LT": "Signed less than (a < b)",
    "LE": "Signed less than or equal (a <= b)",
    "GT": "Signed greater than (a > b)",
    "GE": "Signed greater than or equal (a >= b)",
    "LOG_AND": "Logical AND (a && b)",
    "LOG_OR": "Logical OR (a || b)",
    "LOG_NOT": "Logical NOT (!a)",
    "VAR_REF": "Read variable value",
    "CALL": "Function call (RAM call-frame backed)",
    "INDEX_GET": "Read array element a[i] (bounds check ERR_BOUNDS=2)",
    "MAT_GET": "Read matrix element M[r][c] (bounds check ERR_BOUNDS=2)",
    "FIELD_GET": "Read struct field s.f",
    "ADDR_OF": "Take RAM address of global or local variable (&x)",
    "LOAD_EXPR": "Direct Data RAM word load",
    "POP_EXPR": "Pop top word from explicit user stack",
    "ALLOC_EXPR": "Allocate dynamic block from free-list heap (0x900..0xEFF)",
    "STRUCT_NEW": "Allocate and construct a new struct instance",
    "UART_RX_STATUS": "UART RX byte-available flag (0/1)",
    "UART_GETC_POLL": "Blocking read of 1 byte from UART RX",
    "UART_GETC_TRY": "Non-blocking read of 1 byte from UART RX (-1 if empty)",
    "READ_INPUT": "Read integer/byte from input queue",
    "HLOAD_IDX": "Load canonical 18D Hybit by Master Table index 1..28",
    "HCADD": "18D monoid vector addition (h1 + h2)",
    "CGET": "Read component i (0..17) of an 18D Hybit",
    "CSET": "Return copy of Hybit with component i (0..17) updated",
    "CZERO": "Monoid identity zero vector 0 ∈ ℕ₀¹⁸",
    "CEQ": "Full 18-component Hybit equality (including H*)",
    "HGRD": "Evaluate G1-G4, T1-T2 & HMCL A1 hardware guards (0/1)",
    "HGRD_ASSERT": "Assert guards pass or throw ERR_GUARD=5",
    "CTHETA": "Turning invariant Θ̂ (component 0)",
    "CU": "Curvature invariant U = Qx + Qs + Qa + 4·Qc",
    "CRHO": "Residue invariant ρ = Θ̂ - U",
    "CMOD4": "Mod-4 turning class Θ₄ = Θ̂ mod 4",
    "HNRM2": "14D squared Euclidean norm ‖v‖₂²",
    "HDIST": "14D squared Euclidean distance d₂²(a, b)",
    "HDOT": "14D inner product ⟨a, b⟩₁₄",
    "HPACK": "HISAB serialization word 0, 1, or 2",
    "HCRC": "CRC-32 checksum over 144-bit HISAB frame",
}

CAPABILITIES_22_EN: List[Tuple[str, str, str]] = [
    ("01", "Hijaiyyah numeral system", "Positional base-28 (نب/نت + length + digits ا=0..ي=27)"),
    ("02", "Variables & constants", "صح/صج declarations, const immutability, block shadowing"),
    ("03", "Int, bool, string & Hybit", "طب / طت / طث / طج (canonical 18D vector)"),
    ("04", "Full arithmetic & bitwise ops", "+ - * / % unary neg, and &, |, ^, ~, <<, >>"),
    ("05", "Logic & signed comparisons", "== != < <= > >= (overflow-safe 32-bit) & && || !"),
    ("06", "IF / ELSE branching", "فج with two explicit صب..صت blocks (no dangling-else)"),
    ("07", "FOR & WHILE loops", "Nested فخ and فح loops"),
    ("08", "BREAK & CONTINUE", "Validated فد and فذ loop control"),
    ("09", "Functions & parameters", "Typed صر definitions with lexical symbol tables"),
    ("10", "RETURN & deep recursion", "RAM call-frame recursion (verified depth 41 > RA_DEPTH=32)"),
    ("11", "Arrays, vectors & matrices", "Global & local صخ/صد with runtime ERR_BOUNDS=2 checks"),
    ("12", "Composite structs", "Deterministic صذ layout (scalar=1 word, Hybit=18 words)"),
    ("13", "Memory addressing", "مح (&x) for both global and frame-backed local variables"),
    ("14", "Direct LOAD & STORE", "مخ and فش over Data RAM 0x000..0xEFF"),
    (
        "15",
        "User Stack & Dynamic Heap",
        "PUSH/POP (0x800..0x8FF) & free-list ALLOC/FREE (0x900..0xEFF)",
    ),
    ("16", "Input & Output", "PRINT (فط, 32-bit double-dabble) & EMITS (فظ, ASCII & UTF-8)"),
    ("17", "UART communication", "فع putc, مز status, مس/مش getc RX->TX (verified on COM7)"),
    ("18", "Error handling", "فغ TRY/CATCH & فق THROW (ERR 1..8, zero ra_stack leaks)"),
    (
        "19",
        "18D Codex & geometry ops",
        "HCADD, CGET/CSET, HGRD A1, Θ̂, U, ρ, ‖v‖², d₂², ⟨a,b⟩, HPACK, HCRC",
    ),
    ("20", "Program termination", "Explicit فك HALT and implicit end-of-program HALT"),
    ("21", "Modularization", "Recursive صث IMPORT linker with cycle detection"),
    ("22", "100% Hijaiyyah Standard Library", "6 modules: حسبب, صفف, مصف, ذكر, دخل, قدس"),
]

FULL_GUIDE_EN = (
    """\
═══════════════════════════════════════════════════════════════════════════
  LISAN    /    Source editor — ARCHITECTURE & GUIDE
═══════════════════════════════════════════════════════════════════════════

1. PURE 28-LETTER EXECUTABLE ALPHABET (Σ₂₈) & STAGE 0 FIREWALL
---------------------------------------------------------------------------
Pure executable source permits strictly the 28 canonical Hijaiyyah letters:
  ا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن و ه ي

• Letter #27 (Haa) uses single-codepoint ه (U+0647) without tatwil (U+0640)
  and maps bijectively to Master Table index HM-28:27.
• FORBIDDEN in pure executable source: Latin letters, Latin digits (0-9),
  Arabic-Indic digits (٠-٩), external operators/symbols, punctuation,
  parentheses/brackets, harakat, tatwil, standalone hamza (ء), ta marbuta
  (ة), and invisible characters (ZWJ/ZWNJ/BOM).
• Whitespace Invariance: spaces/newlines are purely visual; compact 0-space
  and spaced sources produce identical token streams and ASTs.

2. EPISTEMIC SEPARATION (CANONICAL GEOMETRY vs DESIGNED SYNTAX)
---------------------------------------------------------------------------
• Geometry-Derived Semantics (UNCHANGED): HM-28-v1.0-HC18D, 18D Hybit over
  monoid (ℕ₀¹⁸, +, 0), 6 canonical guards (G1-G4, T1-T2) & HMCL A1
  (H* == Ka && 2*H* <= Θ̂), invariants Θ̂, U, ρ, Θ₄, 14D metrics (‖v‖², d₂²,
  ⟨a,b⟩₁₄), HISAB framing (HPACK/HCRC), and native letter opcodes 0xE0-0xFB.
• Designed Syntactic Conventions: 99 prefix-free 2-letter tags across 8
  families (ن ص ط ف ح ق م ك), length-prefixed base-28 numerals, ا-terminated
  identifiers over ب..ي, اا-terminated 2-digit base-28 strings, and
  unambiguous Polish prefix LL(1) expressions requiring zero parentheses.

3. POSITIONAL BASE-28 HIJAIYYAH NUMERAL SYSTEM
---------------------------------------------------------------------------
Digit values: ا=0, ب=1, ت=2, ث=3, ..., و=25, ه=26, ي=27
• Non-negative (n >= 0): نب + length letter k (ا=1..ي=28 digits) + d₁..dₖ
• Negative     (n <  0): نت + length letter k + d₁..dₖ (-0 نتاا rejected)
Examples:
  0  -> نب ا ا          (1 digit: 0)
  1  -> نب ا ب          (1 digit: 1)
  28 -> نب ب ب ا        (2 digits: 1×28 + 0)
  -8 -> نت ا ذ          (negative, 1 digit: 8)

4. 12-STAGE EXECUTION CHAIN (28 LETTERS -> TANG NANO 20K SILICON)
---------------------------------------------------------------------------
  [01] 28 Letters Σ₂₈    -> [02] Stage 0 Firewall -> [03] O(n) Lexer
  [04] LL(1) Parser      -> [05] Semantic/Linker  -> [06] CellIRGraph
  [07] H-ISA Compiler    -> [08] Opcodes 0xE0-FB  -> [09] HPG1 v2 + 4-B'
  [10] Reference HVM     -> [11] HCPU RTL PRINT32 -> [12] Tang Nano 20K FPGA

5. HCPU DATA RAM MEMORY MAP (4,096 WORDS)
---------------------------------------------------------------------------
  0x000 - 0x03F (   64 words) : System state, runtime regs, TRY/CATCH stack
  0x040 - 0x3FF (  960 words) : Static segment (globals, arrays, matrices, strings)
  0x400 - 0x6FF (  768 words) : RAM call frames (FP=R14, exceeds RA_DEPTH=32)
  0x700 - 0x7FF (  256 words) : Expression evaluation stack (SP=R15)
  0x800 - 0x8FF (  256 words) : Explicit user stack PUSH (فص) / POP (مد)
  0x900 - 0xEFF (1,536 words) : Dynamic free-list heap ALLOC (مذ) / FREE (فض)
  0xF00 - 0xFFF (  256 words) : Hardware MMIO window (UART, Timer, Trap, SDIO)

6. 22 MANDATORY PROGRAMMING LANGUAGE CAPABILITIES (22/22 COMPLETE)
---------------------------------------------------------------------------
"""
    + "\n".join(f"  ✓ {n}. {t:<32s} : {d}" for n, t, d in CAPABILITIES_22_EN)
    + """

7. EVIDENCE   /   20–21 DECEMBER 2026
---------------------------------------------------------------------------
• The archived suite contains 134 LISAN checks. Newer tests are separate.
• PRINT32 on Tang Nano 20K at 27 MHz, post-route estimate 29.86 MHz.
• 19 distinct programs, 27 initial captures plus 19 CLI captures.
• See bahasa-hijaiyyah/hasil/README.md for the local archive.
• This IDE runs the evaluator, HVM and optional RTL. No board is programmed.
"""
)

MINSKY_PROOF_EN = """
SIMULATION THEOREM   /   Two counters
──────────────────────────────────────────────────────────
Each valid finite program has one tape for all valid starting
labels, non-negative counters, output choices and step counts.
At every loop boundary the projected state equals the machine
state. The proof covers equal final outputs and divergence.

HALT                  Return the selected counter.
INC(r, j)             Increment counter r and jump to j.
JZDEC(r, z, p)        If zero jump to z. Otherwise decrement
                      counter r and jump to p.

Lean 3.51.1   /   Simulation.lean
fetch                 Four cells decode to the instruction.
closure               Valid jumps preserve valid states.
finite_one            One loop iteration simulates one step.
finite_run            Induction on the length of the run.
finite_result         Both sides return the same value.
finite_diverges       Both sides diverge together.
simulation            One tape works for every initial state.

The theorem covers the abstract interpreter model. Universality
also uses the two-counter computability theorem with effective
encoding. The Python translator, compiler and FPGA are outside
the Lean proof. A large integer example tests one input only.

The interactive evaluator has a step budget. Hardware uses
32-bit words. The two sample computations return 12 and 36.
For the 4× tape, the second counter always starts at zero.
"""


class LisanTabEN:
    """100% English Tkinter workbench for the 28-letter Hijaiyyah language."""

    def __init__(self, notebook: ttk.Notebook, root: tk.Tk) -> None:
        self._root = root
        self._busy = False
        self._minsky_buttons = []
        self._tab = ttk.Frame(notebook)
        notebook.add(self._tab, text="  28-Letter Language (Lisan)  ")

        self._catalog = build_catalog()
        self._examples_by_title: Dict[str, Dict[str, Any]] = {}
        for ex in self._catalog["examples"]:
            title, cat, desc = EXAMPLE_META_EN.get(
                ex["file"], (ex["title"], ex["category"], ex["desc"])
            )
            self._examples_by_title[title] = {**ex, "title": title, "category": cat, "desc": desc}

        self._last_result: Optional[Dict[str, Any]] = None
        self._last_minsky: Optional[Dict[str, Any]] = None

        self._selected_title = tk.StringVar()
        self._rx_var = tk.StringVar()
        self._utf8_var = tk.BooleanVar(value=False)
        self._enc_num_var = tk.StringVar(value="2026")
        self._enc_num_out = tk.StringVar(value="")
        self._enc_str_var = tk.StringVar(value="بسم")
        self._tag_family_var = tk.StringVar(value="ALL")
        self._tag_search_var = tk.StringVar(value="")

        self._minsky_preset_var = tk.StringVar(value="add")
        self._minsky_c0_var = tk.StringVar(value="5000")
        self._minsky_c1_var = tk.StringVar(value="34359738368")
        self._minsky_mode_var = tk.StringVar(value="abstract")

        self._build()
        first_title = next(iter(self._examples_by_title), "")
        self._selected_title.set(first_title)
        self._load_selected_example()

    def _build(self) -> None:
        outer = tk.Frame(self._tab, bg=THEME.bg, padx=12, pady=10)
        outer.pack(fill=tk.BOTH, expand=True)

        self._build_topbar(outer)

        paned = ttk.PanedWindow(outer, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        left = tk.Frame(paned, bg=THEME.bg, width=510)
        right = tk.Frame(paned, bg=THEME.bg, width=640)
        paned.add(left, weight=4)
        paned.add(right, weight=6)
        self._paned = paned
        self._sash_fraction = 0.425

        def set_split(event):
            if event.width >= 850:
                # Tk's weighted panes may shrink the editor on remap.
                target = max(445, min(event.width - 555, round(event.width * self._sash_fraction)))
                paned.sashpos(0, target)

        def remember(event):
            w = paned.winfo_width()
            if w >= 850:
                x = max(445, min(w - 555, paned.sashpos(0)))
                paned.sashpos(0, x)
                self._sash_fraction = x / w

        paned.bind("<Configure>", set_split)
        paned.bind("<ButtonRelease-1>", remember, add="+")

        self._build_left_pane(left)
        self._build_right_pane(right)

    def _build_topbar(self, parent: tk.Widget) -> None:
        style = ttk.Style()
        style.configure(
            "LisanEN.TCombobox",
            fieldbackground=THEME.text_bg,
            background=THEME.surface_alt,
            foreground=THEME.fg,
            arrowcolor=THEME.highlight,
            bordercolor=THEME.border,
        )
        style.map(
            "LisanEN.TCombobox",
            fieldbackground=[("readonly", THEME.text_bg)],
            foreground=[("readonly", THEME.fg)],
            selectbackground=[("readonly", THEME.text_bg)],
            selectforeground=[("readonly", THEME.highlight)],
        )
        style.configure("LisanEN.TNotebook", background=THEME.bg, borderwidth=0)
        style.configure(
            "LisanEN.TNotebook.Tab",
            background=THEME.surface,
            foreground=THEME.dim_fg,
            padding=[7, 5],
            font=("Segoe UI", 8, "bold"),
            borderwidth=0,
        )
        style.map(
            "LisanEN.TNotebook.Tab",
            background=[("selected", THEME.highlight)],
            foreground=[("selected", "#071426")],
        )

        bar = tk.Frame(
            parent,
            bg=THEME.surface,
            padx=12,
            pady=8,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        bar.pack(fill=tk.X)

        row1 = tk.Frame(bar, bg=THEME.surface)
        row1.pack(fill=tk.X)

        tk.Label(
            row1,
            text="LISAN    /    Source editor",
            font=("Segoe UI", 11, "bold"),
            fg=THEME.highlight,
            bg=THEME.surface,
        ).pack(side=tk.LEFT)

        self._status_lbl = tk.Label(
            row1,
            text="● READY",
            font=("Consolas", 9, "bold"),
            fg=THEME.success,
            bg=THEME.surface_alt,
            padx=8,
            pady=2,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        self._status_lbl.pack(side=tk.RIGHT)

        tk.Label(
            row1,
            text="Local execution   •   FPGA offline",
            font=("Consolas", 8, "bold"),
            fg=THEME.gold,
            bg=THEME.surface,
        ).pack(side=tk.RIGHT, padx=(8, 4))

        row2 = tk.Frame(bar, bg=THEME.surface)
        row2.pack(fill=tk.X, pady=(6, 0))

        self._btn_run = tk.Button(
            row2,
            text="Run  ·  HVM",
            font=("Segoe UI", 9, "bold"),
            bg=THEME.highlight,
            fg="#071426",
            activebackground="#4DD0E1",
            activeforeground="#071426",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self._run_program(mode="hardware", with_rtl=False),
        )
        self._btn_run.pack(side=tk.LEFT, padx=(0, 6))

        self._btn_rtl = tk.Button(
            row2,
            text="Run  ·  RTL",
            font=("Segoe UI", 9, "bold"),
            bg=THEME.surface_alt,
            fg=THEME.gold,
            activebackground=THEME.gold,
            activeforeground="#071426",
            bd=1,
            relief=tk.FLAT,
            highlightbackground=THEME.gold,
            highlightthickness=1,
            padx=10,
            pady=3,
            cursor="hand2",
            command=lambda: self._run_program(mode="hardware", with_rtl=True),
        )
        self._btn_rtl.pack(side=tk.LEFT, padx=(0, 6))

        self._btn_abs = tk.Button(
            row2,
            text="Abstract",
            font=("Segoe UI", 9, "bold"),
            bg=THEME.surface_alt,
            fg=THEME.success,
            activebackground=THEME.success,
            activeforeground="#071426",
            bd=1,
            relief=tk.FLAT,
            highlightbackground=THEME.success,
            highlightthickness=1,
            padx=10,
            pady=3,
            cursor="hand2",
            command=lambda: self._run_program(mode="abstract", with_rtl=False),
        )
        self._btn_abs.pack(side=tk.LEFT, padx=(0, 12))
        self._proof_panel = None
        self._equivalence = ttk.Button(
            row2, text="Compiler & FPGA", command=self._open_equivalence
        )
        self._equivalence.pack(side=tk.RIGHT, padx=3)


        for txt, cmd in [
            ("Compact", lambda: self._format_editor(compact=True)),
            ("Spaced", lambda: self._format_editor(compact=False)),
            ("Clear", self._clear_editor),
            ("Open .hij", self._open_file),
            ("Save .hij", self._save_file),
        ]:
            tk.Button(
                row2,
                text=txt,
                font=("Consolas", 8),
                bg=THEME.surface_alt,
                fg=THEME.fg,
                activebackground=THEME.highlight,
                activeforeground="#071426",
                bd=0,
                padx=8,
                pady=4,
                cursor="hand2",
                command=cmd,
            ).pack(side=tk.LEFT, padx=2)

    def _build_left_pane(self, parent: tk.Widget) -> None:
        # 1. Example selector
        ex_box = tk.Frame(
            parent,
            bg=THEME.surface,
            padx=10,
            pady=6,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        ex_box.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        tk.Label(
            ex_box,
            text="SAMPLE PROGRAMS",
            font=("Segoe UI", 9, "bold"),
            fg=THEME.gold,
            bg=THEME.surface,
        ).pack(anchor=tk.W)

        combo = ttk.Combobox(
            ex_box,
            textvariable=self._selected_title,
            values=list(self._examples_by_title.keys()),
            state="readonly",
            style="LisanEN.TCombobox",
            font=("Consolas", 9),
        )
        combo.pack(fill=tk.X, pady=(4, 4))
        combo.bind("<<ComboboxSelected>>", lambda _e: self._load_selected_example())

        self._ex_desc_lbl = tk.Label(
            ex_box,
            text="",
            font=("Segoe UI", 8),
            fg=THEME.fg,
            bg=THEME.surface_alt,
            justify=tk.LEFT,
            anchor=tk.W,
            wraplength=380,
            padx=8,
            pady=4,
        )
        self._ex_desc_lbl.pack(fill=tk.X)

        # 4. Encoder (BOTTOM)
        enc_box = tk.Frame(
            parent,
            bg=THEME.surface,
            padx=8,
            pady=5,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        enc_box.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        r1 = tk.Frame(enc_box, bg=THEME.surface)
        r1.pack(fill=tk.X, pady=1)
        tk.Label(
            r1, text="Int→Base28:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface
        ).pack(side=tk.LEFT)
        tk.Entry(
            r1,
            textvariable=self._enc_num_var,
            width=10,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Consolas", 9),
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            r1,
            text="Encode",
            font=("Consolas", 8),
            bg=THEME.surface_alt,
            fg=THEME.highlight,
            bd=0,
            padx=6,
            pady=2,
            cursor="hand2",
            command=self._encode_num,
        ).pack(side=tk.LEFT, padx=2)
        tk.Label(
            r1,
            textvariable=self._enc_num_out,
            font=("Simplified Arabic", 12),
            fg=THEME.gold,
            bg=THEME.surface,
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            r1,
            text="+Insert",
            font=("Consolas", 8),
            bg=THEME.surface_alt,
            fg=THEME.success,
            bd=0,
            padx=6,
            pady=2,
            cursor="hand2",
            command=lambda: (
                self._insert_text(self._enc_num_out.get())
                if self._enc_num_out.get() and not self._enc_num_out.get().startswith("Error")
                else None
            ),
        ).pack(side=tk.RIGHT)

        r2 = tk.Frame(enc_box, bg=THEME.surface)
        r2.pack(fill=tk.X, pady=1)
        tk.Label(
            r2, text="UTF-8→Σ₂₈:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface
        ).pack(side=tk.LEFT)
        tk.Entry(
            r2,
            textvariable=self._enc_str_var,
            width=12,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Simplified Arabic", 11),
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            r2,
            text="Load UTF-8 program",
            font=("Consolas", 8),
            bg=THEME.surface_alt,
            fg=THEME.gold,
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._encode_utf8_and_load,
        ).pack(side=tk.LEFT, padx=4)

        # 3. 28-Letter Keyboard (BOTTOM above encoder)
        kb_box = tk.Frame(
            parent,
            bg=THEME.surface,
            padx=8,
            pady=5,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        kb_box.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        tk.Label(
            kb_box,
            text="28-LETTER KEYBOARD     /     Base 28",
            font=("Consolas", 8, "bold"),
            fg=THEME.gold,
            bg=THEME.surface,
        ).pack(anchor=tk.W, pady=(0, 3))

        kb_grid = tk.Frame(kb_box, bg=THEME.surface)
        kb_grid.pack(fill=tk.X)

        for idx, item in enumerate(self._catalog["alphabet_28"]):
            r, c = divmod(idx, 7)
            col_rtl = 6 - c
            btn = tk.Button(
                kb_grid,
                text=f"{item['letter']}  {item['ord28']}",
                font=("Simplified Arabic", 11, "bold"),
                fg=THEME.fg,
                bg=THEME.surface_alt,
                activebackground=THEME.highlight,
                activeforeground="#071426",
                bd=0,
                pady=1,
                cursor="hand2",
                command=lambda ch=item["letter"]: self._insert_text(ch),
            )
            btn.grid(row=r, column=col_rtl, sticky="ew", padx=1, pady=1)
        for col in range(7):
            kb_grid.columnconfigure(col, weight=1)

        # 2. Source Editor (MIDDLE)
        ed_box = tk.Frame(
            parent,
            bg=THEME.surface,
            padx=10,
            pady=6,
            highlightbackground=THEME.border,
            highlightthickness=1,
        )
        ed_box.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        ed_hdr = tk.Frame(ed_box, bg=THEME.surface)
        ed_hdr.pack(fill=tk.X, pady=(0, 4))

        self._purity_lbl = tk.Label(
            ed_hdr,
            text="✓ PURE 28 LETTERS",
            font=("Consolas", 9, "bold"),
            fg=THEME.success,
            bg=THEME.surface,
        )
        self._purity_lbl.pack(side=tk.LEFT)

        opt_row = tk.Frame(ed_box, bg=THEME.surface)
        opt_row.pack(side=tk.BOTTOM, fill=tk.X, pady=(4, 0))

        tk.Label(
            opt_row, text="UART RX:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface
        ).pack(side=tk.LEFT)
        tk.Entry(
            opt_row,
            textvariable=self._rx_var,
            width=10,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Consolas", 9),
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(4, 10))

        tk.Checkbutton(
            opt_row,
            text="Decode UTF-8 (Arabic)",
            variable=self._utf8_var,
            bg=THEME.surface,
            fg=THEME.fg,
            selectcolor=THEME.text_bg,
            activebackground=THEME.surface,
            activeforeground=THEME.highlight,
            font=("Consolas", 8),
        ).pack(side=tk.RIGHT)

        ed_frame = tk.Frame(ed_box, bg=THEME.text_bg)
        ed_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self._editor, _ = make_text(
            ed_frame,
            font=("Simplified Arabic", 16),
            bg=THEME.text_bg,
            fg=THEME.highlight,
            wrap="word",
            readonly=False,
        )
        self._editor.configure(height=7)
        self._editor.tag_configure("rtl", justify=tk.RIGHT)
        self._editor.bind("<KeyRelease>", lambda _e: self._update_purity_indicator())

    def _build_right_pane(self, parent: tk.Widget) -> None:
        self._right_nb = ttk.Notebook(parent, style="LisanEN.TNotebook")
        self._right_nb.pack(fill=tk.BOTH, expand=True)

        self._build_output_tab()
        self._build_minsky_tab()
        self._build_tokens_tab()
        self._build_hisa_tab()
        self._build_tags_tab()
        self._build_stdlib_tab()
        self._build_guide_tab()

    def _build_output_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text="Output")

        txt, _ = make_text(frame, font=THEME.font_mono_sm, readonly=True)
        self._out_writer = OutputWriter(txt)
        self._out_writer.add_tags(
            {
                "hdr": {"foreground": THEME.highlight, "font": ("Consolas", 10, "bold")},
                "ok": {"foreground": THEME.success, "font": ("Consolas", 10, "bold")},
                "gold": {"foreground": THEME.gold, "font": ("Consolas", 10, "bold")},
                "err": {"foreground": THEME.error, "font": ("Consolas", 10, "bold")},
                "dim": {"foreground": THEME.dim_fg},
                "arab": {"foreground": THEME.highlight, "font": ("Simplified Arabic", 14)},
            }
        )
        self._out_writer.writeln(
            "Ready to execute the 28-Letter Hijaiyyah Programming Language (Lisan).", "hdr"
        )
        self._out_writer.writeln(
            "Select any of the 17 sample programs on the left and click:\n"
            "  • Run  ·  HVM     : Fast 2-way parity (Evaluator == HVM)\n"
            "  • Run  ·  RTL   : Full 3-way parity including Verilog RTL simulation\n"
            "  • Abstract    : Unbounded integer & memory model (Minsky > 32-bit)\n",
            "dim",
        )

    def _build_minsky_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text="Minsky")

        ctrl = tk.Frame(
            frame,
            bg=THEME.surface,
            padx=10,
            pady=8,
            highlightbackground=THEME.success,
            highlightthickness=1,
        )
        ctrl.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            ctrl,
            text="MINSKY    /    Two-counter machine",
            font=("Segoe UI", 9, "bold"),
            fg=THEME.success,
            bg=THEME.surface,
        ).pack(anchor=tk.W)

        btn_row1 = tk.Frame(ctrl, bg=THEME.surface)
        btn_row1.pack(fill=tk.X, pady=(5, 2))
        tk.Button(
            btn_row1,
            text="01    Run example 16   •   Evaluator + HVM",
            font=("Consolas", 8, "bold"),
            bg=THEME.surface_alt,
            fg=THEME.highlight,
            activebackground=THEME.highlight,
            activeforeground="#071426",
            bd=1,
            relief=tk.FLAT,
            highlightbackground=THEME.highlight,
            highlightthickness=1,
            padx=8,
            pady=3,
            anchor=tk.W,
            cursor="hand2",
            command=lambda: self._run_minsky(preset="full16", mode="hardware"),
        ).pack(fill=tk.X)

        btn_row2 = tk.Frame(ctrl, bg=THEME.surface)
        btn_row2.pack(fill=tk.X, pady=(2, 4))
        tk.Button(
            btn_row2,
            text="02    Test beyond 32 bits   •   5000 + 2³⁵",
            font=("Consolas", 8, "bold"),
            bg=THEME.surface_alt,
            fg=THEME.success,
            activebackground=THEME.success,
            activeforeground="#071426",
            bd=1,
            relief=tk.FLAT,
            highlightbackground=THEME.success,
            highlightthickness=1,
            padx=8,
            pady=3,
            anchor=tk.W,
            cursor="hand2",
            command=lambda: self._run_minsky(
                preset="add", c0=5000, c1=34359738368, mode="abstract"
            ),
        ).pack(fill=tk.X)

        custom = tk.Frame(ctrl, bg=THEME.surface_alt, padx=8, pady=5)
        custom.pack(fill=tk.X, pady=(2, 0))

        c_row1 = tk.Frame(custom, bg=THEME.surface_alt)
        c_row1.pack(fill=tk.X)
        tk.Label(
            c_row1, text="Tape:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface_alt
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            c_row1,
            textvariable=self._minsky_preset_var,
            values=["add", "double4x"],
            state="readonly",
            style="LisanEN.TCombobox",
            width=8,
            font=("Consolas", 8),
        ).pack(side=tk.LEFT, padx=(3, 8))

        tk.Label(
            c_row1, text="c0:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface_alt
        ).pack(side=tk.LEFT)
        tk.Entry(
            c_row1,
            textvariable=self._minsky_c0_var,
            width=7,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Consolas", 8),
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(3, 8))

        tk.Label(
            c_row1, text="c1:", font=("Consolas", 8), fg=THEME.dim_fg, bg=THEME.surface_alt
        ).pack(side=tk.LEFT)
        tk.Entry(
            c_row1,
            textvariable=self._minsky_c1_var,
            width=14,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Consolas", 8),
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(3, 8))

        ttk.Combobox(
            c_row1,
            textvariable=self._minsky_mode_var,
            values=["abstract", "hardware"],
            state="readonly",
            style="LisanEN.TCombobox",
            width=8,
            font=("Consolas", 8),
        ).pack(side=tk.LEFT)

        c_row2 = tk.Frame(custom, bg=THEME.surface_alt)
        c_row2.pack(fill=tk.X, pady=(4, 0))
        tk.Button(
            c_row2,
            text="Run simulation",
            font=("Consolas", 8, "bold"),
            bg=THEME.gold,
            fg="#071426",
            bd=0,
            padx=10,
            pady=3,
            cursor="hand2",
            command=self._run_minsky_custom,
        ).pack(side=tk.LEFT)
        tk.Button(
            c_row2,
            text="Load in editor",
            font=("Consolas", 8),
            bg=THEME.surface,
            fg=THEME.highlight,
            bd=0,
            padx=10,
            pady=3,
            cursor="hand2",
            command=self._load_last_minsky_to_editor,
        ).pack(side=tk.RIGHT)

        self._minsky_buttons = [
            w
            for row in (btn_row1, btn_row2, c_row2)
            for w in row.winfo_children()
            if isinstance(w, tk.Button)
        ]
        ttk.Button(c_row2, text="Lean proof", command=self._proof).pack(side=tk.RIGHT, padx=4)
        txt_box = tk.Frame(frame, bg=THEME.bg)
        txt_box.pack(fill=tk.BOTH, expand=True)
        txt, _ = make_text(txt_box, font=THEME.font_mono_sm, readonly=True)
        self._minsky_writer = OutputWriter(txt)
        self._minsky_writer.add_tags(
            {
                "ok": {"foreground": THEME.success, "font": ("Consolas", 10, "bold")},
                "gold": {"foreground": THEME.gold, "font": ("Consolas", 10, "bold")},
                "err": {"foreground": THEME.error, "font": ("Consolas", 10, "bold")},
            }
        )
        self._minsky_writer.set_text(MINSKY_PROOF_EN)

    def _build_tokens_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text="Tokens & IR")

        self._sem_lbl = tk.Label(
            frame,
            text="Run a program to inspect Semantic Analysis, module imports, and CellIRGraph.",
            font=("Consolas", 9),
            fg=THEME.gold,
            bg=THEME.surface,
            anchor=tk.W,
            justify=tk.LEFT,
            padx=8,
            pady=6,
        )
        self._sem_lbl.pack(fill=tk.X, pady=(0, 6))

        cols = ("idx", "tag", "kind", "raw", "val", "desc")
        wrap = tk.Frame(frame, bg=THEME.bg)
        wrap.pack(fill=tk.BOTH, expand=True)
        self._token_tree = ttk.Treeview(wrap, columns=cols, show="headings")
        for cid, label, width in [
            ("idx", "#", 45),
            ("tag", "Tag", 55),
            ("kind", "Token", 125),
            ("raw", "Raw (Σ₂₈)", 115),
            ("val", "Value", 90),
            ("desc", "Description", 260),
        ]:
            self._token_tree.heading(cid, text=label)
            self._token_tree.column(cid, width=width, anchor=tk.W)
        sb = ttk.Scrollbar(wrap, command=self._token_tree.yview)
        self._token_tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._token_tree.pack(fill=tk.BOTH, expand=True)

    def _build_hisa_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text="H-ISA")

        txt, _ = make_text(frame, font=THEME.font_mono_sm, readonly=True)
        self._hisa_writer = OutputWriter(txt)
        self._hisa_writer.set_text(
            "Run a program in Hardware Mode (Eval + HVM or 3-Way RTL) to inspect\n"
            "the HPG1 v2 container, 4-B' overlay verification, native opcodes 0xE0-0xFB,\n"
            "and full compiled H-ISA assembly."
        )

    def _build_tags_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text=f"{self._catalog['tag_count']} Tags")

        flt = tk.Frame(frame, bg=THEME.surface, padx=8, pady=6)
        flt.pack(fill=tk.X, pady=(0, 6))

        tk.Label(flt, text="Family:", font=("Consolas", 9), fg=THEME.dim_fg, bg=THEME.surface).pack(
            side=tk.LEFT
        )
        fam_vals = ["ALL"] + [
            f"{f['prefix']} · {FAMILY_EN.get(f['prefix'], f['en'])}"
            for f in self._catalog["families"]
        ]
        fam_cb = ttk.Combobox(
            flt,
            textvariable=self._tag_family_var,
            values=fam_vals,
            state="readonly",
            style="LisanEN.TCombobox",
            width=26,
            font=("Consolas", 9),
        )
        fam_cb.pack(side=tk.LEFT, padx=(4, 10))
        fam_cb.bind("<<ComboboxSelected>>", lambda _e: self._populate_tags())

        tk.Label(flt, text="Search:", font=("Consolas", 9), fg=THEME.dim_fg, bg=THEME.surface).pack(
            side=tk.LEFT
        )
        search_ent = tk.Entry(
            flt,
            textvariable=self._tag_search_var,
            width=20,
            bg=THEME.text_bg,
            fg=THEME.fg,
            insertbackground=THEME.fg,
            font=("Consolas", 9),
            relief=tk.FLAT,
        )
        search_ent.pack(side=tk.LEFT, padx=4)
        search_ent.bind("<KeyRelease>", lambda _e: self._populate_tags())

        tk.Button(
            flt,
            text="+ Insert Tag",
            font=("Consolas", 8, "bold"),
            bg=THEME.surface_alt,
            fg=THEME.highlight,
            bd=0,
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._insert_selected_tag,
        ).pack(side=tk.RIGHT)

        wrap = tk.Frame(frame, bg=THEME.bg)
        wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("tag", "kind", "fam", "desc")
        self._tag_tree = ttk.Treeview(wrap, columns=cols, show="headings")
        for cid, label, width in [
            ("tag", "Tag", 60),
            ("kind", "Token", 130),
            ("fam", "Family", 150),
            ("desc", "Description", 340),
        ]:
            self._tag_tree.heading(cid, text=label)
            self._tag_tree.column(cid, width=width, anchor=tk.W)
        self._tag_tree.bind("<Double-1>", lambda _e: self._insert_selected_tag())
        sb = ttk.Scrollbar(wrap, command=self._tag_tree.yview)
        self._tag_tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._tag_tree.pack(fill=tk.BOTH, expand=True)
        self._populate_tags()

    def _build_stdlib_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text=f"Stdlib ({len(self._catalog['stdlib'])})")

        top = tk.Frame(frame, bg=THEME.surface, padx=8, pady=6)
        top.pack(fill=tk.X, pady=(0, 6))
        tk.Label(
            top,
            text="6 PURE 28-LETTER STANDARD LIBRARY MODULES (imported via صث):",
            font=("Consolas", 9, "bold"),
            fg=THEME.gold,
            bg=THEME.surface,
        ).pack(side=tk.LEFT)

        txt, _ = make_text(frame, font=THEME.font_mono_sm, readonly=True)
        writer = OutputWriter(txt)
        for mod in self._catalog["stdlib"]:
            title_en, desc_en = STDLIB_EN.get(mod["file"], (mod["title"], mod["desc"]))
            writer.writeln(
                f"══ {title_en} — bahasa-hijaiyyah/stdlib/{mod['file']} "
                f"({mod['letters']} letters) ══"
            )
            writer.writeln(f"  Description : {desc_en}")
            writer.writeln(f"  Functions   : {', '.join(mod['functions'])}")
            writer.writeln(f"  Pure Source : {mod['compact']}\n")

    def _build_guide_tab(self) -> None:
        frame = tk.Frame(self._right_nb, bg=THEME.bg, padx=8, pady=8)
        self._right_nb.add(frame, text="Guide")

        txt, _ = make_text(frame, font=THEME.font_mono_sm, readonly=True)
        OutputWriter(txt).set_text(FULL_GUIDE_EN)

    # ── Editor & Helper Actions ──────────────────────────────────

    def _open_equivalence(self):
        from .proof_panel import ProofPanel

        if self._proof_panel is None or not self._proof_panel.win.winfo_exists():
            self._proof_panel = ProofPanel(self._root, self._get_source)
        self._proof_panel.win.deiconify()
        self._proof_panel.win.lift()

    def _proof(self):
        path = Path(__file__).resolve().parents[2] / "bahasa-hijaiyyah/hasil/formal/Simulation.lean"
        if not path.is_file():
            messagebox.showerror("Proof unavailable", str(path), parent=self._root)
            return
        win = tk.Toplevel(self._root)
        win.title("Simulation.lean   /   Abstract two-counter theorem")
        win.geometry("860x620")
        ttk.Button(
            win, text="Open proof folder", command=lambda: webbrowser.open(path.parent.as_uri())
        ).pack(anchor="w")
        text, _ = make_text(win, font=("Consolas", 10), readonly=True)
        OutputWriter(text).set_text(path.read_text("utf8"))
        text.see("1.0")

    def _get_source(self) -> str:
        return self._editor.get("1.0", "end-1c")

    def _set_source(self, text: str) -> None:
        self._editor.delete("1.0", tk.END)
        self._editor.insert("1.0", text)
        self._editor.tag_add("rtl", "1.0", tk.END)
        self._update_purity_indicator()

    def _insert_text(self, snippet: str) -> None:
        self._editor.insert(tk.INSERT, snippet)
        self._editor.tag_add("rtl", "1.0", tk.END)
        self._editor.focus_set()
        self._update_purity_indicator()

    def _clear_editor(self) -> None:
        self._set_source("")

    def _update_purity_indicator(self) -> None:
        info = inspect_lisan_purity(self._get_source())
        if not self._get_source().strip():
            self._purity_lbl.configure(text="EMPTY SOURCE", fg=THEME.dim_fg)
        elif info["valid"]:
            sp = "0 spaces" if info["spaces"] == 0 else f"{info['spaces']} visual spaces"
            self._purity_lbl.configure(
                text=f"✓ PURE 28 LETTERS ({info['letters']} letters, {sp})",
                fg=THEME.success,
            )
        else:
            bad = f"{info['bad_char']!r} ({info['bad_hex']}) @ idx {info['bad_index']}"
            self._purity_lbl.configure(
                text=f"✗ FORBIDDEN: {bad}",
                fg=THEME.error,
            )

    def _load_selected_example(self) -> None:
        ex = self._examples_by_title.get(self._selected_title.get())
        if not ex:
            return
        self._set_source(ex["spaced"])
        self._rx_var.set(ex.get("rx_default", ""))
        self._utf8_var.set(bool(ex.get("utf8_default", False)))
        self._ex_desc_lbl.configure(
            text=f"[{ex['category']} · {ex['letters']} pure letters] {ex['desc']}"
        )

    def _format_editor(self, *, compact: bool) -> None:
        src = self._get_source()
        res = encode_helper({"kind": "format", "source": src, "compact": compact})
        if res.get("ok") and res.get("formatted"):
            self._set_source(res["formatted"])
        elif compact:
            self._set_source("".join(src.split()))

    def _open_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Open Hijaiyyah Source File (.hij)",
            filetypes=[("Hijaiyyah Source", "*.hij"), ("All files", "*.*")],
        )
        if path:
            try:
                self._set_source(Path(path).read_bytes().decode("utf8"))
            except (OSError, UnicodeError) as exc:
                messagebox.showerror("Open failed", str(exc), parent=self._root)

    def _save_file(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Hijaiyyah Source File (.hij)",
            defaultextension=".hij",
            filetypes=[("Hijaiyyah Source", "*.hij"), ("All files", "*.*")],
        )
        if path:
            try:
                Path(path).write_bytes(self._get_source().encode("utf8"))
            except (OSError, UnicodeError) as exc:
                messagebox.showerror("Save failed", str(exc), parent=self._root)

    def _encode_num(self) -> None:
        res = encode_helper({"kind": "num", "value": self._enc_num_var.get()})
        self._enc_num_out.set(res["encoded"] if res.get("ok") else f"Error: {res.get('error')}")

    def _encode_utf8_and_load(self) -> None:
        res = encode_helper({"kind": "str_utf8", "value": self._enc_str_var.get()})
        if res.get("ok"):
            self._set_source(res["program_spaced"])
            self._utf8_var.set(True)
        else:
            messagebox.showerror("UTF-8 encoder", str(res.get("error")), parent=self._root)

    def _populate_tags(self) -> None:
        for row in self._tag_tree.get_children():
            self._tag_tree.delete(row)
        fam = self._tag_family_var.get()
        fam_prefix = fam.split(" ", 1)[0] if fam != "ALL" else "ALL"
        q = self._tag_search_var.get().strip().lower()
        for t in self._catalog["tags"]:
            if fam_prefix != "ALL" and t["family"] != fam_prefix:
                continue
            fam_en = FAMILY_EN.get(t["family"], t["family"])
            desc_en = TAG_DESC_EN.get(t["kind"], t["kind"])
            if q and not (
                q in t["tag"]
                or q in t["kind"].lower()
                or q in desc_en.lower()
                or q in fam_en.lower()
            ):
                continue
            self._tag_tree.insert(
                "",
                tk.END,
                values=(t["tag"], t["kind"], f"{t['family']} · {fam_en}", desc_en),
            )

    def _insert_selected_tag(self) -> None:
        sel = self._tag_tree.selection()
        if not sel:
            return
        vals = self._tag_tree.item(sel[0], "values")
        if vals:
            self._insert_text(str(vals[0]))

    # ── Execution Workers ────────────────────────────────────────

    def _set_busy(self, busy: bool, label: str = "● READY") -> None:
        self._busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for btn in (self._btn_run, self._btn_rtl, self._btn_abs, *self._minsky_buttons):
            btn.configure(state=state)
        self._status_lbl.configure(text=label, fg=THEME.gold if busy else THEME.success)

    def _launch(self, task, render, label):
        if self._busy:
            return
        self._set_busy(True, label)
        result = queue.SimpleQueue()

        def worker():
            try:
                result.put(task())
            except Exception as exc:
                result.put(
                    dict(ok=False, error=str(exc), stage="EXECUTION", error_type=type(exc).__name__)
                )

        def poll():
            if result.empty():
                self._root.after(40, poll)
                return
            try:
                render(result.get())
            except Exception as exc:
                self._set_busy(False, "ERROR")
                self._status_lbl.configure(fg=THEME.error)
                messagebox.showerror("Result error", str(exc), parent=self._root)
            finally:
                if self._busy:
                    self._set_busy(False, "ERROR")

        try:
            threading.Thread(target=worker, daemon=True).start()
        except RuntimeError as exc:
            result.put(dict(ok=False, stage="START", error_type="RuntimeError", error=str(exc)))
        self._root.after(10, poll)

    def _finish(self, res, prefix=""):
        status = outcome(res)
        self._set_busy(False, "● " + prefix + status)
        if status not in ("PASS", "COMPLETE"):
            self._status_lbl.configure(fg=THEME.warning if status == "RTL SKIPPED" else THEME.error)
        return status

    def _run_program(self, *, mode: str, with_rtl: bool) -> None:
        if self._busy:
            return
        args = dict(
            source=self._get_source(),
            mode=mode,
            with_rtl=with_rtl,
            rx_input=self._rx_var.get(),
            strict_no_whitespace=False,
            lang="en",
        )
        utf8 = self._utf8_var.get()
        self._right_nb.select(0)

        def done(res):
            if args["source"] != self._get_source() or args["rx_input"] != self._rx_var.get():
                res = dict(
                    ok=False,
                    stage="EDITOR",
                    error_type="Changed input",
                    error="Source or input changed during execution. Run again.",
                )
            self._render_run_result(res, utf8)

        self._launch(lambda: execute_source(args), done, "● RUNNING…")

    def _render_run_result(self, res: Dict[str, Any], utf8=None) -> None:
        self._last_result = res
        status = self._finish(res)
        if not res.get("ok"):
            self._status_lbl.configure(fg=THEME.error)
            self._out_writer.clear()
            self._hisa_writer.set_text("No compilation available for this run.")
            self._token_tree.delete(*self._token_tree.get_children())
            self._sem_lbl.configure(text="No analysis available")
            self._out_writer.writeln(
                f"✗ ERROR AT STAGE {res.get('stage')} ({res.get('error_type')})", "err"
            )
            self._out_writer.writeln(str(res.get("error", "")))
            return

        self._out_writer.clear()
        self._out_writer.writeln(
            f"{status}    /    {res['mode'].upper()}    /    {res['elapsed_ms']} ms",
            "ok" if status in ("PASS", "COMPLETE") else "err",
        )
        pur = res["purity"]
        self._out_writer.writeln(
            f"  Σ₂₈ Purity    : {pur['letter_count']} pure letters · {res['token_count']} tokens · "
            f"Whitespace Invariant = {'YES' if pur['ws_invariant'] else 'NO'}",
            "gold",
        )
        if res.get("two_way_parity") is not None:
            p2 = "✓ MATCH (Evaluator == HVM)" if res["two_way_parity"] else "✗ MISMATCH"
            self._out_writer.writeln(
                f"  2-Way Parity  : {p2}", "ok" if res["two_way_parity"] else "err"
            )
        if res.get("three_way_parity") is not None:
            p3 = (
                "✓ MATCH (Evaluator == HVM == HCPU RTL)"
                if res["three_way_parity"]
                else "✗ MISMATCH"
            )
            self._out_writer.writeln(
                f"  3-Way Parity  : {p3}", "ok" if res["three_way_parity"] else "err"
            )
        elif res.get("rtl_requested") and not res.get("rtl_available"):
            self._out_writer.writeln(
                "  RTL Notice    : iverilog/vvp not found on PATH — RTL simulation skipped.",
                "dim",
            )

        use_utf8 = self._utf8_var.get() if utf8 is None else utf8
        for eng in (res.get("evaluator"), res.get("hvm"), res.get("rtl")):
            if not eng:
                continue
            self._out_writer.writeln(f"\n── {eng['engine']} ──", "hdr")
            status_txt = "HALTED" if eng["halted"] else "NOT HALTED"
            self._out_writer.writeln(f"  Status  : {status_txt} · Cycles/Steps: {eng['cycles']}")
            prints_str = f"[{', '.join(eng['prints'])}]" if eng["prints"] else "(none)"
            self._out_writer.writeln(f"  PRINT   : {prints_str}", "gold")
            txt_val = eng["utf8_text"] if use_utf8 else eng["text"]
            self._out_writer.writeln(
                f"  EMITS   : {txt_val!r} ({'UTF-8' if use_utf8 else 'ASCII'})"
            )
            self._out_writer.writeln(f"  UART Hex: {eng['uart_hex'] or '—'}", "dim")
            if eng.get("error"):
                self._out_writer.writeln(f"  Error   : {eng['error']}", "err")

        self._out_writer.writeln(
            "\n── Compact 0-Space Source (100% Pure 28 Canonical Letters) ──", "hdr"
        )
        self._out_writer.writeln(res.get("compact_source", ""), "arab")
        self._out_writer._w.see("1.0")

        sem = res.get("semantic") or {}
        cir = res.get("cell_ir") or {}
        nodes_n = cir.get("node_count", 0)
        subs_n = cir.get("subroutine_count", 0)
        self._sem_lbl.configure(
            text=(
                f"Imported Modules: {', '.join(sem.get('loaded_modules') or []) or '(none)'}  |  "
                f"Functions: {', '.join(sem.get('functions') or []) or '(main)'}  |  "
                f"CellIR: {nodes_n} nodes, {subs_n} subroutines "
                f"({cir.get('source_language', 'bahasa-hijaiyyah-28')})"
            )
        )
        for row in self._token_tree.get_children():
            self._token_tree.delete(row)
        for t in res.get("tokens", []):
            self._token_tree.insert(
                "",
                tk.END,
                values=(
                    t["index"],
                    t["tag"],
                    t["kind"],
                    t["raw"],
                    t["value"] or "—",
                    TAG_DESC_EN.get(t["kind"], t["kind"]),
                ),
            )

        comp = res.get("compilation")
        if comp:
            ov = "✓ ov=OK" if comp["hpg1_overlay_ok"] else f"✗ {comp['hpg1_overlay_reason']}"
            rw = "✓ OK" if comp["hpg1_raw_ok"] else f"✗ {comp['hpg1_raw_reason']}"
            ops = ", ".join(comp["native_opcodes"]) or "(none)"
            hlp = ", ".join(comp["helpers"]) or "(none)"
            cw = comp["code_words"]
            sr = comp["static_ram_words"]
            header = (
                f"══════════════════ HPG1 v2 CONTAINER & H-ISA ══════════════════\n"
                f"  H-ISA Code Words  : {cw} words (static RAM: {sr} words)\n"
                f"  HPG1 SHA-256      : {comp['hpg1_sha256']}\n"
                f"  load_check_raw    : {rw}\n"
                f"  4-B' Overlay      : {ov}\n"
                f"  Native 0xE0-0xFB  : {ops}\n"
                f"  Runtime Helpers   : {hlp}\n"
                f"════════════════════ H-ISA ASSEMBLY (base=0) ══════════════════\n\n"
                f"{comp['assembly']}\n"
            )
            self._hisa_writer.set_text(header)
        else:
            self._hisa_writer.set_text(
                "Abstract Mode (unbounded ℤ) does not compile to 32-bit H-ISA.\n"
                "Run in Hardware Mode (Eval + HVM / 3-Way RTL) to inspect H-ISA & HPG1 v2."
            )

    def _run_minsky_custom(self) -> None:
        c0 = self._minsky_c0_var.get().strip()
        c1 = self._minsky_c1_var.get().strip()
        self._run_minsky(
            preset=self._minsky_preset_var.get(),
            c0=c0,
            c1=c1,
            mode=self._minsky_mode_var.get(),
        )

    def _run_minsky(
        self,
        *,
        preset: str,
        c0: int = 5000,
        c1: int = 1 << 35,
        mode: str = "abstract",
    ) -> None:
        args = dict(preset=preset, c0=c0, c1=c1, mode=mode, with_rtl=False)
        self._launch(
            lambda: run_minsky_experiment(args), self._render_minsky_result, "● RUNNING MINSKY…"
        )

    def _render_minsky_result(self, res: Dict[str, Any]) -> None:
        self._last_minsky = res
        status = self._finish(res, "MINSKY ")
        self._minsky_writer.clear()
        if not res.get("ok"):
            self._minsky_writer.writeln(f"✗ MINSKY ERROR: {res.get('error')}\n", "err")
            self._minsky_writer.writeln(MINSKY_PROOF_EN)
            self._minsky_writer._w.see("1.0")
            return

        meta = res.get("minsky_meta") or {}
        ev = res.get("evaluator") or {}
        self._minsky_writer.writeln(
            f"MINSKY    /    {status}", "ok" if status in ("PASS", "COMPLETE") else "err"
        )
        self._minsky_writer.writeln(f"  Preset / Formula : {meta.get('expected_formula')}", "gold")
        obs = ", ".join(ev.get("prints", []))
        self._minsky_writer.writeln(
            f"  Observed Output  : [{obs}]", "ok" if status in ("PASS", "COMPLETE") else "err"
        )
        if meta.get("exceeds_32bit"):
            self._minsky_writer.writeln(
                "  Observation      : This result exceeds the 32-bit unsigned range.",
                "gold",
            )
        self._minsky_writer.writeln(
            f"  Pure Σ₂₈ Source  : {meta.get('pure_letter_count')} letters · "
            f"Evaluator Steps: {ev.get('cycles')}"
            + (f" · HVM Cycles: {res['hvm']['cycles']}" if res.get("hvm") else "")
            + "\n"
        )
        self._minsky_writer.writeln(MINSKY_PROOF_EN)
        self._minsky_writer._w.see("1.0")

    def _load_last_minsky_to_editor(self) -> None:
        if self._busy:
            return
        if self._last_minsky and self._last_minsky.get("spaced_source"):
            self._set_source(self._last_minsky["spaced_source"])
            self._rx_var.set("")
            self._render_run_result(self._last_minsky)
            self._right_nb.select(0)
