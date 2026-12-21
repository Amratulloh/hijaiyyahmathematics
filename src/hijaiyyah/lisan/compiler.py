"""Stage 6: Full memory-backed compiler from validated Hijaiyyah AST/CellIR to H-ISA.

Memory map inside HCPU 4,096-word Data RAM (``0x000..0xEFF`` usable, ``0xFE0..0xFFF`` MMIO):
    0x000        SP_CALL      Software call-frame stack pointer (init 0x400, grows up)
    0x001        SP_USER      Explicit user stack pointer (init 0x800, grows up)
    0x002        HEAP_TOP     Dynamic heap bump pointer (init 0x900, grows up)
    0x003        FREE_HEAD    Dynamic heap free-list head pointer (init 0)
    0x004        TRY_DEPTH    Active TRY/CATCH handler nesting depth (init 0)
    0x005        ERR_CODE     Last thrown error code
    0x008..0x009 SCRATCH_EMIT 2-word buffer for dynamic single-char EMITS
    0x00A..0x00F SCRATCH      Runtime temporary words
    0x010..0x02F TRY_STACK    Up to 8 nested TRY entries (4 words each: id, fp, sp, esp)
    0x040..0x3FF STATIC       Globals, strings, arrays, matrices (rows/cols header at base-2/-1)
    0x400..0x6FF CALL_STACK   RAM activation frames for arbitrary recursion (> RA_DEPTH=32!)
    0x700..0x7FF EVAL_STACK   Expression temporary stack (pointed to by R15)
    0x800..0x8FF USER_STACK   Explicit PUSH/POP stack (RAM-backed, overlay-friendly)
    0x900..0xEFF HEAP         Dynamic heap with free-list reuse ([size, next, payload...])

Registers (strictly ``R0..R15``, ``H0..H15``):
    R0  : Zero base / scratch
    R1  : Primary result / return value
    R2  : Secondary operand / return-ID on function return
    R3-R12 : Temporaries & runtime subroutine registers
    R14 : Current frame pointer (FP)
    R15 : Expression evaluation stack pointer (ESP, init 0x700)
    H0  : Scratch accumulator for native letter opcodes 0xE0..0xFB & HLOAD
    H1..H14 : Hybit expression evaluation stack & function return (H1)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from hijaiyyah.cells.ir import CellIRGraph
from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.hisa.assembler import assemble
from hijaiyyah.lisan.alphabet import (
    ERR_BOUNDS,
    ERR_CODEX_RANGE,
    ERR_COMP_RANGE,
    ERR_DIV_ZERO,
    ERR_GUARD,
    ERR_OOM,
    ERR_STACK_OVERFLOW,
    ERR_STACK_UNDERFLOW,
    LETTER_MNEMONIC_BY_CHAR,
    letter_to_master_index,
)
from hijaiyyah.lisan.ast_nodes import (
    AddrOf,
    AllocExpr,
    ArrayDecl,
    AssignStmt,
    BinaryOp,
    BoolLit,
    BreakStmt,
    CallExpr,
    CodexOp,
    ConstDecl,
    ContinueStmt,
    Expr,
    ExprStmt,
    FieldAssignStmt,
    FieldGet,
    FnDef,
    ForStmt,
    FreeStmt,
    HaltStmt,
    HybitLetterLit,
    HybitWordLit,
    IfStmt,
    IndexAssignStmt,
    IndexGet,
    IntLit,
    LoadExpr,
    MatAssignStmt,
    MatGet,
    MatrixDecl,
    PopExpr,
    PrintIntStmt,
    PrintStrStmt,
    PushStmt,
    ReturnStmt,
    Stmt,
    StoreStmt,
    StrLit,
    StructNew,
    ThrowStmt,
    TryCatchStmt,
    UartExpr,
    UartPutcStmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhileStmt,
)
from hijaiyyah.lisan.cell_ir_lower import lower_to_cell_ir
from hijaiyyah.lisan.semantic import SemanticInfo

# ── Fixed RAM addresses ─────────────────────────────────────────────────────
ADDR_SP_CALL = 0x000
ADDR_SP_USER = 0x001
ADDR_HEAP_TOP = 0x002
ADDR_FREE_HEAD = 0x003
ADDR_TRY_DEPTH = 0x004
ADDR_ERR_CODE = 0x005
ADDR_SCRATCH_EMIT = 0x008
ADDR_TRY_STACK = 0x010  # 8 slots * 4 words = 32 words (0x010..0x02F)
ADDR_STATIC_START = 0x040
ADDR_STATIC_END = 0x3FF
ADDR_CALL_STACK_START = 0x400
ADDR_CALL_STACK_END = 0x6FF
ADDR_EVAL_STACK_START = 0x700
ADDR_EVAL_STACK_END = 0x7FF
ADDR_USER_STACK_START = 0x800
ADDR_USER_STACK_END = 0x8FF
ADDR_HEAP_START = 0x900
ADDR_HEAP_END = 0xEFF
MAX_TRY_DEPTH = 8
MAX_IMEM_WORDS = 4096
LOADER_BASE = 64


class LisanCompileError(HijaiyyahError):
    """Raised when a program exceeds HCPU code/RAM limits or cannot be lowered."""


@dataclass
class CompiledLisanProgram:
    """Complete compiled artifact spanning CellIR, H-ISA assembly, and machine words."""

    cell_ir: CellIRGraph
    assembly_lines: List[str]
    words_base0: List[int]
    words_base64: List[int]
    static_ram_words: int
    code_words: int
    string_table: Dict[str, int] = field(default_factory=dict)
    fn_labels: Dict[str, str] = field(default_factory=dict)
    used_native_opcodes: List[str] = field(default_factory=list)
    used_helpers: List[str] = field(default_factory=list)

    @property
    def assembly_text(self) -> str:
        return "\n".join(self.assembly_lines) + "\n"


@dataclass
class _VarSlot:
    is_global: bool
    is_array_or_matrix: bool
    is_hybit: bool
    offset: int  # RAM address if global, FP offset if local
    array_size: int = 0


@dataclass
class _FnLayout:
    fn: FnDef
    entry_label: str
    dispatch_label: str
    frame_size: int
    param_slots: Dict[str, _VarSlot]
    call_sites: List[Tuple[int, str]] = field(default_factory=list)


class _Compiler:
    def __init__(self, info: SemanticInfo) -> None:
        self.info = info
        self.prog = info.linked_program
        self.lines: list[str] = []
        self._lbl_seq = 0
        self._static_ptr = ADDR_STATIC_START
        self._strings: dict[str, int] = {}
        self._globals: dict[str, _VarSlot] = {}
        self._global_order: list[ConstDecl | VarDecl | ArrayDecl | MatrixDecl] = []
        self._decl_slots: dict[int, _VarSlot] = {}
        self._scopes: list[dict[str, _VarSlot]] = []
        self._fns: dict[str, _FnLayout] = {}
        self._current_fn: Optional[_FnLayout] = None
        self._loop_stack: list[Tuple[str, str]] = []  # (break_label, continue_label)
        self._try_handlers: list[Tuple[int, str]] = []
        self._next_try_id = 1
        self._next_ret_id = 1
        self._helpers_needed: set[str] = set()
        self._native_ops: set[str] = set()
        self._h_depth = 1  # H0 reserved for native letter ops / HLOAD scratch

    # ── Helpers for assembly emission ───────────────────────────────────────

    def _lbl(self, prefix: str = "L") -> str:
        self._lbl_seq += 1
        return f"{prefix}_{self._lbl_seq}"

    def _emit(self, instr: str) -> None:
        self.lines.append(f"        {instr}")

    def _emit_label(self, label: str) -> None:
        self.lines.append(f"{label}:")

    def _emit_load_imm(self, dst: str, value: int) -> None:
        u = value & 0xFFFFFFFF
        if u <= 0xFFF:
            self._emit(f"MOVI    {dst}, {u}")
        elif u <= 0xFFFFFF:
            self._emit(f"MOVI    {dst}, {u >> 12}")
            self._emit(f"SHLI    {dst}, {dst}, 12")
            if u & 0xFFF:
                self._emit(f"ORI     {dst}, {dst}, {u & 0xFFF}")
        else:
            hi = (u >> 20) & 0xFFF
            mid = (u >> 10) & 0x3FF
            lo = u & 0x3FF
            self._emit(f"MOVI    {dst}, {hi}")
            self._emit(f"SHLI    {dst}, {dst}, 10")
            if mid:
                self._emit(f"ORI     {dst}, {dst}, {mid}")
            self._emit(f"SHLI    {dst}, {dst}, 10")
            if lo:
                self._emit(f"ORI     {dst}, {dst}, {lo}")

    def _emit_ram_load(self, dst: str, addr: int, addr_reg: str = "R0") -> None:
        if addr < 0x800:
            self._emit(f"MOVI    {addr_reg}, 0")
            self._emit(f"LOAD    {dst}, {addr_reg}, {addr}")
        else:
            self._emit_load_imm(addr_reg, addr)
            self._emit(f"LOAD    {dst}, {addr_reg}, 0")

    def _emit_ram_store(self, src: str, addr: int, addr_reg: str = "R0") -> None:
        if addr < 0x800:
            self._emit(f"MOVI    {addr_reg}, 0")
            self._emit(f"STORE   {src}, {addr_reg}, {addr}")
        else:
            self._emit_load_imm(addr_reg, addr)
            self._emit(f"STORE   {src}, {addr_reg}, 0")

    def _emit_jeq_far(self, target: str) -> None:
        skip = self._lbl("sk")
        self._emit(f"JNE     {skip}")
        self._emit(f"JMP     {target}")
        self._emit_label(skip)

    def _emit_jne_far(self, target: str) -> None:
        skip = self._lbl("sk")
        self._emit(f"JEQ     {skip}")
        self._emit(f"JMP     {target}")
        self._emit_label(skip)

    def _emit_esp_push(self, reg: str) -> None:
        self._emit(f"STORE   {reg}, R15, 0")
        self._emit("ADDI    R15, R15, 1")

    def _emit_esp_pop(self, reg: str) -> None:
        self._emit("ADDI    R15, R15, -1")
        self._emit(f"LOAD    {reg}, R15, 0")

    def _emit_hpush(self, hreg: str) -> None:
        """Save 18 components of ``hreg`` onto the expression stack (R15)."""
        for i in range(18):
            self._emit(f"CGET    R9, {hreg}, {i}")
            self._emit(f"STORE   R9, R15, {i}")
        self._emit("ADDI    R15, R15, 18")

    def _emit_hpop(self, hreg: str) -> None:
        """Restore 18 components of ``hreg`` from the expression stack (R15)."""
        self._emit("ADDI    R15, R15, -18")
        for i in range(18):
            self._emit(f"LOAD    R9, R15, {i}")
            self._emit(f"CSET    {hreg}, R9, {i}")

    def _emit_store_hybit_addr(self, hreg: str, addr_reg: str) -> None:
        for i in range(18):
            self._emit(f"CGET    R9, {hreg}, {i}")
            self._emit(f"STORE   R9, {addr_reg}, {i}")

    def _emit_load_hybit_addr(self, hreg: str, addr_reg: str) -> None:
        self._emit(f"CZERO   {hreg}")
        for i in range(18):
            self._emit(f"LOAD    R9, {addr_reg}, {i}")
            self._emit(f"CSET    {hreg}, R9, {i}")

    def _emit_signed_lt(self, dst: str, left: str, right: str) -> None:
        same_lbl = self._lbl("slt_eq")
        done_lbl = self._lbl("slt_ok")
        self._emit(f"XOR     R12, {left}, {right}")
        self._emit("SHRI    R12, R12, 31")
        self._emit("CMPI    R12, 0")
        self._emit(f"JEQ     {same_lbl}")
        self._emit(f"SHRI    {dst}, {left}, 31")
        self._emit(f"JMP     {done_lbl}")
        self._emit_label(same_lbl)
        self._emit(f"SUB     R12, {left}, {right}")
        self._emit(f"SHRI    {dst}, R12, 31")
        self._emit_label(done_lbl)

    def _emit_throw_imm(self, code: int) -> None:
        self._helpers_needed.add("throw")
        self._emit_load_imm("R4", code)
        self._emit("JMP     __rt_throw")

    def _emit_check_rt_err(self) -> None:
        """Check R4 error code returned by a leaf runtime helper (keeps ra_stack balanced)."""
        self._helpers_needed.add("throw")
        ok_lbl = self._lbl("rt_ok")
        self._emit("CMPI    R4, 0")
        self._emit(f"JEQ     {ok_lbl}")
        self._emit("JMP     __rt_throw")
        self._emit_label(ok_lbl)

    def _emit_bounds_check(self, idx_reg: str, limit_reg: str, scratch: str = "R9") -> None:
        """Throw ERR_BOUNDS unless 0 <= idx_reg < limit_reg (signed)."""
        fail_lbl = self._lbl("bnd_fl")
        ok_lbl = self._lbl("bnd_ok")
        # idx < 0? (sign bit == 1)
        self._emit(f"SHRI    {scratch}, {idx_reg}, 31")
        self._emit(f"CMPI    {scratch}, 0")
        self._emit(f"JNE     {fail_lbl}")
        # idx < limit?
        self._emit_signed_lt(scratch, idx_reg, limit_reg)
        self._emit(f"CMPI    {scratch}, 0")
        self._emit(f"JNE     {ok_lbl}")
        self._emit_label(fail_lbl)
        self._emit_throw_imm(ERR_BOUNDS)
        self._emit_label(ok_lbl)

    # ── Static allocation & string interning ────────────────────────────────

    def _alloc_static(self, words: int) -> int:
        addr = self._static_ptr
        if addr + words - 1 > ADDR_STATIC_END:
            raise LisanCompileError(
                f"Static RAM overflow at {addr:#x} (+{words} words > {ADDR_STATIC_END:#x})"
            )
        self._static_ptr += words
        return addr

    def _intern_string(self, s: str) -> int:
        if s in self._strings:
            return self._strings[s]
        addr = self._alloc_static(len(s) + 1)
        self._strings[s] = addr
        return addr

    def _collect_strings_expr(self, expr: Expr) -> None:
        if isinstance(expr, StrLit):
            self._intern_string(expr.value)
        elif isinstance(expr, UnaryOp):
            self._collect_strings_expr(expr.operand)
        elif isinstance(expr, BinaryOp):
            self._collect_strings_expr(expr.left)
            self._collect_strings_expr(expr.right)
        elif isinstance(expr, CallExpr):
            for a in expr.args:
                self._collect_strings_expr(a)
        elif isinstance(expr, IndexGet):
            self._collect_strings_expr(expr.base)
            self._collect_strings_expr(expr.index)
        elif isinstance(expr, MatGet):
            self._collect_strings_expr(expr.matrix)
            self._collect_strings_expr(expr.row)
            self._collect_strings_expr(expr.col)
        elif isinstance(expr, FieldGet):
            self._collect_strings_expr(expr.base)
        elif isinstance(expr, LoadExpr):
            self._collect_strings_expr(expr.addr)
        elif isinstance(expr, AllocExpr):
            self._collect_strings_expr(expr.words)
        elif isinstance(expr, CodexOp):
            for a in expr.args:
                self._collect_strings_expr(a)

    def _collect_strings_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, (ConstDecl, VarDecl)):
            self._collect_strings_expr(stmt.init)
        elif isinstance(stmt, AssignStmt):
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, IndexAssignStmt):
            self._collect_strings_expr(stmt.base)
            self._collect_strings_expr(stmt.index)
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, MatAssignStmt):
            self._collect_strings_expr(stmt.matrix)
            self._collect_strings_expr(stmt.row)
            self._collect_strings_expr(stmt.col)
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, FieldAssignStmt):
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, IfStmt):
            self._collect_strings_expr(stmt.cond)
            for s in stmt.then_body:
                self._collect_strings_stmt(s)
            for s in stmt.else_body:
                self._collect_strings_stmt(s)
        elif isinstance(stmt, WhileStmt):
            self._collect_strings_expr(stmt.cond)
            for s in stmt.body:
                self._collect_strings_stmt(s)
        elif isinstance(stmt, ForStmt):
            self._collect_strings_stmt(stmt.init)
            self._collect_strings_expr(stmt.cond)
            self._collect_strings_stmt(stmt.step)
            for s in stmt.body:
                self._collect_strings_stmt(s)
        elif isinstance(stmt, ReturnStmt) and stmt.value is not None:
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, ExprStmt):
            self._collect_strings_expr(stmt.expr)
        elif isinstance(stmt, StoreStmt):
            self._collect_strings_expr(stmt.addr)
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, PushStmt):
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, FreeStmt):
            self._collect_strings_expr(stmt.ptr)
        elif isinstance(stmt, PrintIntStmt):
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, PrintStrStmt):
            self._collect_strings_expr(stmt.value)
        elif isinstance(stmt, UartPutcStmt):
            self._collect_strings_expr(stmt.byte)
        elif isinstance(stmt, TryCatchStmt):
            for s in stmt.try_body:
                self._collect_strings_stmt(s)
            for s in stmt.catch_body:
                self._collect_strings_stmt(s)
        elif isinstance(stmt, ThrowStmt):
            self._collect_strings_expr(stmt.code)
        elif isinstance(stmt, HaltStmt):
            self._collect_strings_expr(stmt.exit_code)

    # ── Function frame planning ─────────────────────────────────────────────

    def _collect_locals(self, stmts: Sequence[Stmt], cur: int) -> int:
        for s in stmts:
            if isinstance(s, (ConstDecl, VarDecl)):
                is_h = s.typ.is_hybit()
                self._decl_slots[id(s)] = _VarSlot(False, False, is_h, cur)
                cur += 18 if is_h else 1
            elif isinstance(s, ArrayDecl):
                self._decl_slots[id(s)] = _VarSlot(False, True, False, cur, array_size=s.size)
                cur += s.size
            elif isinstance(s, MatrixDecl):
                self._decl_slots[id(s)] = _VarSlot(False, True, False, cur + 2)
                cur += 2 + s.rows * s.cols
            elif isinstance(s, IfStmt):
                cur = self._collect_locals(s.then_body, cur)
                cur = self._collect_locals(s.else_body, cur)
            elif isinstance(s, WhileStmt):
                cur = self._collect_locals(s.body, cur)
            elif isinstance(s, ForStmt):
                cur = self._collect_locals([s.init], cur)
                cur = self._collect_locals(s.body, cur)
            elif isinstance(s, TryCatchStmt):
                cur = self._collect_locals(s.try_body, cur)
                self._decl_slots[id(s)] = _VarSlot(False, False, False, cur)
                cur += 1
                cur = self._collect_locals(s.catch_body, cur)
        return cur

    def _plan_globals_and_functions(self) -> None:
        # Allocate globals
        for g in self.prog.globals:
            if isinstance(g, (ConstDecl, VarDecl)):
                is_h = g.typ.is_hybit()
                addr = self._alloc_static(18 if is_h else 1)
                slot = _VarSlot(True, False, is_h, addr)
                self._globals[g.name] = slot
                self._decl_slots[id(g)] = slot
                self._global_order.append(g)
            elif isinstance(g, ArrayDecl):
                addr = self._alloc_static(g.size)
                slot = _VarSlot(True, True, False, addr, array_size=g.size)
                self._globals[g.name] = slot
                self._decl_slots[id(g)] = slot
                self._global_order.append(g)
            elif isinstance(g, MatrixDecl):
                hdr = self._alloc_static(2 + g.rows * g.cols)
                slot = _VarSlot(True, True, False, hdr + 2)
                self._globals[g.name] = slot
                self._decl_slots[id(g)] = slot
                self._global_order.append(g)

        # Also allocate top-level TRY catch err vars & inline locals inside body
        self._alloc_top_level_try_vars(self.prog.body)

        # Plan functions (each gets RAM frame: [prev_fp, ret_id, params..., locals...])
        for idx, fn in enumerate(self.prog.functions):
            param_slots: dict[str, _VarSlot] = {}
            off = 2
            for p in fn.params:
                is_h = p.typ.is_hybit()
                param_slots[p.name] = _VarSlot(False, False, is_h, off)
                off += 18 if is_h else 1
            off = self._collect_locals(fn.body, off)
            self._fns[fn.name] = _FnLayout(
                fn=fn,
                entry_label=f"fn_{idx}",
                dispatch_label=f"fn_{idx}_ret",
                frame_size=off,
                param_slots=param_slots,
            )

        # Collect all string literals
        for g in self.prog.globals:
            self._collect_strings_stmt(g)
        for fn in self.prog.functions:
            for s in fn.body:
                self._collect_strings_stmt(s)
        for s in self.prog.body:
            self._collect_strings_stmt(s)

    def _alloc_top_level_try_vars(self, stmts: Sequence[Stmt]) -> None:
        for s in stmts:
            if isinstance(s, (ConstDecl, VarDecl)):
                is_h = s.typ.is_hybit()
                addr = self._alloc_static(18 if is_h else 1)
                self._decl_slots[id(s)] = _VarSlot(True, False, is_h, addr)
            elif isinstance(s, ArrayDecl):
                addr = self._alloc_static(s.size)
                self._decl_slots[id(s)] = _VarSlot(True, True, False, addr, array_size=s.size)
            elif isinstance(s, MatrixDecl):
                hdr = self._alloc_static(2 + s.rows * s.cols)
                self._decl_slots[id(s)] = _VarSlot(True, True, False, hdr + 2)
            elif isinstance(s, IfStmt):
                self._alloc_top_level_try_vars(s.then_body)
                self._alloc_top_level_try_vars(s.else_body)
            elif isinstance(s, WhileStmt):
                self._alloc_top_level_try_vars(s.body)
            elif isinstance(s, ForStmt):
                self._alloc_top_level_try_vars([s.init])
                self._alloc_top_level_try_vars(s.body)
            elif isinstance(s, TryCatchStmt):
                self._alloc_top_level_try_vars(s.try_body)
                addr = self._alloc_static(1)
                self._decl_slots[id(s)] = _VarSlot(True, False, False, addr)
                self._alloc_top_level_try_vars(s.catch_body)

    def _lookup_slot(self, name: str) -> _VarSlot:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        if name in self._globals:
            return self._globals[name]
        raise LisanCompileError(f"Unallocated symbol '{name}'")

    def _expr_is_hybit(self, expr: Expr) -> bool:
        if isinstance(expr, (HybitLetterLit, HybitWordLit)):
            return True
        if isinstance(expr, VarRef):
            return self._lookup_slot(expr.name).is_hybit
        if isinstance(expr, CallExpr):
            return self._fns[expr.name].fn.ret_type.is_hybit()
        if isinstance(expr, FieldGet):
            return self.info.structs[expr.struct_name].field_types[expr.field_name].is_hybit()
        if isinstance(expr, CodexOp):
            return expr.op in ("HLOAD_IDX", "HCADD", "CSET", "CZERO")
        return False

    # ── Main compilation driver ─────────────────────────────────────────────

    def compile(self) -> CompiledLisanProgram:
        cell_ir = lower_to_cell_ir(self.info)
        self._plan_globals_and_functions()

        # Prologue: initialize runtime pointers and base registers
        self.lines.append("; Compiled by hijaiyyah.lisan (bahasa-hijaiyyah 28-letter compiler)")
        self._emit("MOVI    R0, 0")
        self._emit("MOVI    R14, 0")
        self._emit_load_imm("R15", ADDR_EVAL_STACK_START)
        self._emit_load_imm("R1", ADDR_CALL_STACK_START)
        self._emit_ram_store("R1", ADDR_SP_CALL)
        self._emit_load_imm("R1", ADDR_USER_STACK_START)
        self._emit_ram_store("R1", ADDR_SP_USER)
        self._emit_load_imm("R1", ADDR_HEAP_START)
        self._emit_ram_store("R1", ADDR_HEAP_TOP)
        self._emit("MOVI    R1, 0")
        self._emit_ram_store("R1", ADDR_FREE_HEAD)
        self._emit_ram_store("R1", ADDR_TRY_DEPTH)
        self._emit_ram_store("R1", ADDR_ERR_CODE)
        self._emit_ram_store("R1", ADDR_SCRATCH_EMIT + 1)

        # Initialize interned static strings (1 char per word, 0-terminated for EMITS)
        for text, base_addr in self._strings.items():
            for i, ch in enumerate(text):
                self._emit_load_imm("R1", ord(ch))
                self._emit_ram_store("R1", base_addr + i)
            self._emit("MOVI    R1, 0")
            self._emit_ram_store("R1", base_addr + len(text))

        # Initialize globals & matrix headers
        for g in self._global_order:
            if isinstance(g, MatrixDecl):
                ptr = self._globals[g.name].offset
                self._emit_load_imm("R1", g.rows)
                self._emit_ram_store("R1", ptr - 2)
                self._emit_load_imm("R1", g.cols)
                self._emit_ram_store("R1", ptr - 1)
            elif isinstance(g, (ConstDecl, VarDecl)):
                slot = self._globals[g.name]
                if slot.is_hybit:
                    self._compile_hybit(g.init, "H1")
                    self._emit_load_imm("R3", slot.offset)
                    self._emit_store_hybit_addr("H1", "R3")
                else:
                    self._compile_expr(g.init)
                    self._emit_ram_store("R1", slot.offset)

        # Emit top-level body
        self._scopes.append({})
        for s in self.prog.body:
            self._compile_stmt(s)
        self._scopes.pop()
        self._emit("HALT")

        # Emit user functions
        for layout in self._fns.values():
            self._current_fn = layout
            self._scopes.append(dict(layout.param_slots))
            self._emit_label(layout.entry_label)
            for s in layout.fn.body:
                self._compile_stmt(s)
            # Implicit return 0 for fall-through
            if layout.fn.ret_type.is_hybit():
                self._emit("CZERO   H1")
            else:
                self._emit("MOVI    R1, 0")
            self._emit_fn_epilogue(layout)
            self._scopes.pop()
            self._emit_label(layout.dispatch_label)
            for ret_id, ret_lbl in layout.call_sites:
                self._emit_load_imm("R5", ret_id)
                self._emit("CMP     R2, R5")
                self._emit_jeq_far(ret_lbl)
            self._emit("HALT")
        self._current_fn = None

        # Emit TRY/CATCH dispatcher if any TRY blocks exist
        if self._try_handlers:
            self._emit_label("__rt_catch_dispatch")
            for tid, tlbl in self._try_handlers:
                self._emit_load_imm("R5", tid)
                self._emit("CMP     R2, R5")
                self._emit_jeq_far(tlbl)
            self._emit("HALT")

        # Emit needed runtime helpers (iteratively because helpers may require throw)
        emitted: set[str] = set()
        while True:
            pending = sorted(self._helpers_needed - emitted)
            if not pending:
                break
            for name in pending:
                emitted.add(name)
                self._emit_helper(name)

        asm_source = "\n".join(self.lines) + "\n"
        words_b0 = assemble(asm_source, base=0)
        if len(words_b0) > MAX_IMEM_WORDS:
            raise LisanCompileError(
                f"Compiled program has {len(words_b0)} words (max {MAX_IMEM_WORDS})"
            )
        if len(words_b0) > MAX_IMEM_WORDS - LOADER_BASE:
            raise LisanCompileError(
                f"Compiled program has {len(words_b0)} words "
                f"(exceeds loader limit {MAX_IMEM_WORDS - LOADER_BASE})"
            )
        words_b64 = assemble(asm_source, base=LOADER_BASE)

        return CompiledLisanProgram(
            cell_ir=cell_ir,
            assembly_lines=list(self.lines),
            words_base0=words_b0,
            words_base64=words_b64,
            static_ram_words=self._static_ptr - ADDR_STATIC_START,
            code_words=len(words_b0),
            string_table=dict(self._strings),
            fn_labels={k: v.entry_label for k, v in self._fns.items()},
            used_native_opcodes=sorted(self._native_ops),
            used_helpers=sorted(emitted),
        )

    def _emit_fn_epilogue(self, layout: _FnLayout) -> None:
        # Pop RAM frame: SP_CALL = R14, R2 = MEM[R14+1] (ret_id), R14 = MEM[R14+0] (prev_fp)
        self._emit_ram_store("R14", ADDR_SP_CALL)
        self._emit("LOAD    R2, R14, 1")
        self._emit("LOAD    R14, R14, 0")
        self._emit(f"JMP     {layout.dispatch_label}")

    # ── Statement lowering ──────────────────────────────────────────────────

    def _compile_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, (ConstDecl, VarDecl)):
            slot = self._decl_slots[id(stmt)]
            if slot.is_hybit:
                self._compile_hybit(stmt.init, "H1")
                if slot.is_global:
                    self._emit_load_imm("R3", slot.offset)
                else:
                    self._emit(f"ADDI    R3, R14, {slot.offset}")
                self._emit_store_hybit_addr("H1", "R3")
            else:
                self._compile_expr(stmt.init)
                if slot.is_global:
                    self._emit_ram_store("R1", slot.offset)
                else:
                    self._emit(f"STORE   R1, R14, {slot.offset}")
            self._scopes[-1][stmt.name] = slot
            return

        if isinstance(stmt, ArrayDecl):
            slot = self._decl_slots[id(stmt)]
            if not slot.is_global:
                self._emit("MOVI    R1, 0")
                for i in range(stmt.size):
                    self._emit(f"STORE   R1, R14, {slot.offset + i}")
            self._scopes[-1][stmt.name] = slot
            return

        if isinstance(stmt, MatrixDecl):
            slot = self._decl_slots[id(stmt)]
            if slot.is_global:
                self._emit_load_imm("R1", stmt.rows)
                self._emit_ram_store("R1", slot.offset - 2)
                self._emit_load_imm("R1", stmt.cols)
                self._emit_ram_store("R1", slot.offset - 1)
            else:
                self._emit_load_imm("R1", stmt.rows)
                self._emit(f"STORE   R1, R14, {slot.offset - 2}")
                self._emit_load_imm("R1", stmt.cols)
                self._emit(f"STORE   R1, R14, {slot.offset - 1}")
                self._emit("MOVI    R1, 0")
                for i in range(stmt.rows * stmt.cols):
                    self._emit(f"STORE   R1, R14, {slot.offset + i}")
            self._scopes[-1][stmt.name] = slot
            return

        if isinstance(stmt, AssignStmt):
            slot = self._lookup_slot(stmt.name)
            if slot.is_hybit:
                self._compile_hybit(stmt.value, "H1")
                if slot.is_global:
                    self._emit_load_imm("R3", slot.offset)
                else:
                    self._emit(f"ADDI    R3, R14, {slot.offset}")
                self._emit_store_hybit_addr("H1", "R3")
            else:
                self._compile_expr(stmt.value)
                if slot.is_global:
                    self._emit_ram_store("R1", slot.offset)
                else:
                    self._emit(f"STORE   R1, R14, {slot.offset}")
            return

        if isinstance(stmt, IndexAssignStmt):
            arr_sz = 0
            if isinstance(stmt.base, VarRef):
                arr_sz = self._lookup_slot(stmt.base.name).array_size
            self._compile_expr(stmt.base)
            self._emit_esp_push("R1")
            self._compile_expr(stmt.index)
            if arr_sz > 0:
                self._emit_load_imm("R6", arr_sz)
                self._emit_bounds_check("R1", "R6")
            self._emit_esp_push("R1")
            self._compile_expr(stmt.value)
            self._emit_esp_pop("R3")  # index
            self._emit_esp_pop("R4")  # base
            self._emit("ADD     R4, R4, R3")
            self._emit("STORE   R1, R4, 0")
            return

        if isinstance(stmt, MatAssignStmt):
            self._compile_expr(stmt.matrix)
            self._emit_esp_push("R1")
            self._compile_expr(stmt.row)
            self._emit_esp_push("R1")
            self._compile_expr(stmt.col)
            self._emit_esp_push("R1")
            self._compile_expr(stmt.value)
            self._emit_esp_pop("R5")  # col
            self._emit_esp_pop("R4")  # row
            self._emit_esp_pop("R3")  # base
            self._emit("LOAD    R7, R3, -2")  # rows
            self._emit("LOAD    R6, R3, -1")  # cols
            self._emit_bounds_check("R4", "R7")
            self._emit_bounds_check("R5", "R6")
            self._emit("MUL     R4, R4, R6")
            self._emit("ADD     R4, R4, R5")
            self._emit("ADD     R3, R3, R4")
            self._emit("STORE   R1, R3, 0")
            return

        if isinstance(stmt, FieldAssignStmt):
            layout = self.info.structs[stmt.struct_name]
            off = layout.field_offsets[stmt.field_name]
            ft = layout.field_types[stmt.field_name]
            slot = self._lookup_slot(stmt.base_name)
            if slot.is_global:
                self._emit_ram_load("R3", slot.offset)
            else:
                self._emit(f"LOAD    R3, R14, {slot.offset}")
            self._emit_esp_push("R3")
            if ft.is_hybit():
                self._compile_hybit(stmt.value, "H1")
                self._emit_esp_pop("R3")
                if off:
                    self._emit(f"ADDI    R3, R3, {off}")
                self._emit_store_hybit_addr("H1", "R3")
            else:
                self._compile_expr(stmt.value)
                self._emit_esp_pop("R3")
                self._emit(f"STORE   R1, R3, {off}")
            return

        if isinstance(stmt, IfStmt):
            else_lbl = self._lbl("else")
            end_lbl = self._lbl("endif")
            self._compile_expr(stmt.cond)
            self._emit("CMPI    R1, 0")
            if stmt.else_body:
                self._emit_jeq_far(else_lbl)
                self._scopes.append({})
                for s in stmt.then_body:
                    self._compile_stmt(s)
                self._scopes.pop()
                self._emit(f"JMP     {end_lbl}")
                self._emit_label(else_lbl)
                self._scopes.append({})
                for s in stmt.else_body:
                    self._compile_stmt(s)
                self._scopes.pop()
                self._emit_label(end_lbl)
            else:
                self._emit_jeq_far(end_lbl)
                self._scopes.append({})
                for s in stmt.then_body:
                    self._compile_stmt(s)
                self._scopes.pop()
                self._emit_label(end_lbl)
            return

        if isinstance(stmt, WhileStmt):
            cond_lbl = self._lbl("wh_c")
            end_lbl = self._lbl("wh_e")
            self._emit_label(cond_lbl)
            self._compile_expr(stmt.cond)
            self._emit("CMPI    R1, 0")
            self._emit_jeq_far(end_lbl)
            self._loop_stack.append((end_lbl, cond_lbl))
            self._scopes.append({})
            for s in stmt.body:
                self._compile_stmt(s)
            self._scopes.pop()
            self._loop_stack.pop()
            self._emit(f"JMP     {cond_lbl}")
            self._emit_label(end_lbl)
            return

        if isinstance(stmt, ForStmt):
            cond_lbl = self._lbl("for_c")
            step_lbl = self._lbl("for_s")
            end_lbl = self._lbl("for_e")
            self._scopes.append({})
            self._compile_stmt(stmt.init)
            self._emit_label(cond_lbl)
            self._compile_expr(stmt.cond)
            self._emit("CMPI    R1, 0")
            self._emit_jeq_far(end_lbl)
            self._loop_stack.append((end_lbl, step_lbl))
            self._scopes.append({})
            for s in stmt.body:
                self._compile_stmt(s)
            self._scopes.pop()
            self._loop_stack.pop()
            self._emit_label(step_lbl)
            self._compile_stmt(stmt.step)
            self._emit(f"JMP     {cond_lbl}")
            self._emit_label(end_lbl)
            self._scopes.pop()
            return

        if isinstance(stmt, BreakStmt):
            self._emit(f"JMP     {self._loop_stack[-1][0]}")
            return

        if isinstance(stmt, ContinueStmt):
            self._emit(f"JMP     {self._loop_stack[-1][1]}")
            return

        if isinstance(stmt, ReturnStmt):
            assert self._current_fn is not None
            if stmt.value is None:
                self._emit("MOVI    R1, 0")
            elif self._current_fn.fn.ret_type.is_hybit():
                self._compile_hybit(stmt.value, "H1")
            else:
                self._compile_expr(stmt.value)
            self._emit_fn_epilogue(self._current_fn)
            return

        if isinstance(stmt, ExprStmt):
            if self._expr_is_hybit(stmt.expr):
                self._compile_hybit(stmt.expr, "H1")
            else:
                self._compile_expr(stmt.expr)
            return

        if isinstance(stmt, StoreStmt):
            self._compile_expr(stmt.addr)
            self._emit_esp_push("R1")
            self._compile_expr(stmt.value)
            self._emit_esp_pop("R3")
            self._emit("STORE   R1, R3, 0")
            return

        if isinstance(stmt, PushStmt):
            self._compile_expr(stmt.value)
            self._emit_ram_load("R3", ADDR_SP_USER)
            self._emit_load_imm("R4", ADDR_USER_STACK_END + 1)
            ok_lbl = self._lbl("psh_ok")
            self._emit("CMP     R3, R4")
            self._emit(f"JNE     {ok_lbl}")
            self._emit_throw_imm(ERR_STACK_OVERFLOW)
            self._emit_label(ok_lbl)
            self._emit("STORE   R1, R3, 0")
            self._emit("ADDI    R3, R3, 1")
            self._emit_ram_store("R3", ADDR_SP_USER)
            return

        if isinstance(stmt, FreeStmt):
            self._helpers_needed.add("free")
            self._compile_expr(stmt.ptr)
            self._emit("MOV     R3, R1")
            self._emit("CALL    __rt_free")
            return

        if isinstance(stmt, PrintIntStmt):
            self._compile_expr(stmt.value)
            self._emit("PRINT   R1")
            return

        if isinstance(stmt, PrintStrStmt):
            if isinstance(stmt.value, StrLit):
                addr = self._intern_string(stmt.value.value)
                self._emit(f"EMITS   {addr}")
            else:
                self._helpers_needed.add("emits_dyn")
                self._compile_expr(stmt.value)
                self._emit("MOV     R3, R1")
                self._emit("CALL    __rt_emits_dyn")
            return

        if isinstance(stmt, UartPutcStmt):
            self._compile_expr(stmt.byte)
            self._emit("ANDI    R1, R1, 0xFF")
            skip_lbl = self._lbl("putc_sk")
            self._emit("CMPI    R1, 0")
            self._emit(f"JEQ     {skip_lbl}")
            self._emit_ram_store("R1", ADDR_SCRATCH_EMIT)
            self._emit("MOVI    R1, 0")
            self._emit_ram_store("R1", ADDR_SCRATCH_EMIT + 1)
            self._emit(f"EMITS   {ADDR_SCRATCH_EMIT}")
            self._emit_label(skip_lbl)
            return

        if isinstance(stmt, TryCatchStmt):
            tid = self._next_try_id
            self._next_try_id += 1
            catch_lbl = self._lbl("catch")
            end_lbl = self._lbl("try_end")
            self._try_handlers.append((tid, catch_lbl))

            # Push TRY frame [handler_id, saved_fp, saved_sp_call, saved_esp]
            self._emit_ram_load("R3", ADDR_TRY_DEPTH)
            self._emit("SHLI    R4, R3, 2")
            self._emit(f"ADDI    R4, R4, {ADDR_TRY_STACK}")
            self._emit_load_imm("R5", tid)
            self._emit("STORE   R5, R4, 0")
            self._emit("STORE   R14, R4, 1")
            self._emit_ram_load("R5", ADDR_SP_CALL)
            self._emit("STORE   R5, R4, 2")
            self._emit("STORE   R15, R4, 3")
            self._emit("ADDI    R3, R3, 1")
            self._emit_ram_store("R3", ADDR_TRY_DEPTH)

            self._scopes.append({})
            for s in stmt.try_body:
                self._compile_stmt(s)
            self._scopes.pop()

            # Normal exit: pop TRY frame
            self._emit_ram_load("R3", ADDR_TRY_DEPTH)
            self._emit("ADDI    R3, R3, -1")
            self._emit_ram_store("R3", ADDR_TRY_DEPTH)
            self._emit(f"JMP     {end_lbl}")

            # Catch block: bind ERR_CODE into err_name
            self._emit_label(catch_lbl)
            self._emit_ram_load("R1", ADDR_ERR_CODE)
            err_slot = self._decl_slots[id(stmt)]
            if err_slot.is_global:
                self._emit_ram_store("R1", err_slot.offset)
            else:
                self._emit(f"STORE   R1, R14, {err_slot.offset}")
            self._scopes.append({stmt.err_name: err_slot})
            for s in stmt.catch_body:
                self._compile_stmt(s)
            self._scopes.pop()
            self._emit_label(end_lbl)
            return

        if isinstance(stmt, ThrowStmt):
            self._helpers_needed.add("throw")
            self._compile_expr(stmt.code)
            self._emit("MOV     R4, R1")
            self._emit("JMP     __rt_throw")
            return

        if isinstance(stmt, HaltStmt):
            self._compile_expr(stmt.exit_code)
            self._emit("HALT")
            return

        raise LisanCompileError(f"Unsupported statement: {type(stmt)!r}")

    # ── Scalar / Pointer Expression lowering (result in R1) ─────────────────

    def _compile_expr(self, expr: Expr) -> None:
        if isinstance(expr, IntLit):
            self._emit_load_imm("R1", expr.value)
            return
        if isinstance(expr, BoolLit):
            self._emit(f"MOVI    R1, {1 if expr.value else 0}")
            return
        if isinstance(expr, StrLit):
            addr = self._intern_string(expr.value)
            self._emit_load_imm("R1", addr)
            return
        if isinstance(expr, VarRef):
            slot = self._lookup_slot(expr.name)
            if slot.is_array_or_matrix:
                if slot.is_global:
                    self._emit_load_imm("R1", slot.offset)
                else:
                    self._emit(f"ADDI    R1, R14, {slot.offset}")
            elif slot.is_global:
                self._emit_ram_load("R1", slot.offset)
            else:
                self._emit(f"LOAD    R1, R14, {slot.offset}")
            return
        if isinstance(expr, UnaryOp):
            self._compile_expr(expr.operand)
            if expr.op == "NEG":
                self._emit("MOVI    R2, 0")
                self._emit("SUB     R1, R2, R1")
            elif expr.op == "BIT_NOT":
                self._emit("NOT     R1, R1")
            elif expr.op == "LOG_NOT":
                t_lbl = self._lbl("not_t")
                e_lbl = self._lbl("not_e")
                self._emit("CMPI    R1, 0")
                self._emit(f"JEQ     {t_lbl}")
                self._emit("MOVI    R1, 0")
                self._emit(f"JMP     {e_lbl}")
                self._emit_label(t_lbl)
                self._emit("MOVI    R1, 1")
                self._emit_label(e_lbl)
            return
        if isinstance(expr, BinaryOp):
            if expr.op == "LOG_AND":
                false_lbl = self._lbl("and_f")
                end_lbl = self._lbl("and_e")
                self._compile_expr(expr.left)
                self._emit("CMPI    R1, 0")
                self._emit_jeq_far(false_lbl)
                self._compile_expr(expr.right)
                self._emit("CMPI    R1, 0")
                self._emit_jeq_far(false_lbl)
                self._emit("MOVI    R1, 1")
                self._emit(f"JMP     {end_lbl}")
                self._emit_label(false_lbl)
                self._emit("MOVI    R1, 0")
                self._emit_label(end_lbl)
                return
            if expr.op == "LOG_OR":
                true_lbl = self._lbl("or_t")
                end_lbl = self._lbl("or_e")
                self._compile_expr(expr.left)
                self._emit("CMPI    R1, 0")
                self._emit_jne_far(true_lbl)
                self._compile_expr(expr.right)
                self._emit("CMPI    R1, 0")
                self._emit_jne_far(true_lbl)
                self._emit("MOVI    R1, 0")
                self._emit(f"JMP     {end_lbl}")
                self._emit_label(true_lbl)
                self._emit("MOVI    R1, 1")
                self._emit_label(end_lbl)
                return

            self._compile_expr(expr.left)
            self._emit_esp_push("R1")
            self._compile_expr(expr.right)
            self._emit("MOV     R4, R1")   # rhs
            self._emit_esp_pop("R3")       # lhs

            op = expr.op
            if op == "ADD":
                self._emit("ADD     R1, R3, R4")
            elif op == "SUB":
                self._emit("SUB     R1, R3, R4")
            elif op == "MUL":
                self._emit("MUL     R1, R3, R4")
            elif op == "DIV":
                self._helpers_needed.add("divmod")
                self._emit("CALL    __rt_divmod")  # R1 = quotient, R4 = err
                self._emit_check_rt_err()
            elif op == "MOD":
                self._helpers_needed.add("divmod")
                self._emit("CALL    __rt_divmod")
                self._emit_check_rt_err()
                self._emit("MOV     R1, R2")       # R2 = remainder
            elif op == "BIT_AND":
                self._emit("AND     R1, R3, R4")
            elif op == "BIT_OR":
                self._emit("OR      R1, R3, R4")
            elif op == "BIT_XOR":
                self._emit("XOR     R1, R3, R4")
            elif op == "SHL":
                self._emit("SHL     R1, R3, R4")
            elif op == "SHR":
                self._emit("SHR     R1, R3, R4")
            elif op == "EQ":
                self._emit("CMP     R3, R4")
                self._emit("FRD     R1")
                self._emit("SHRI    R1, R1, 1")
                self._emit("ANDI    R1, R1, 1")
            elif op == "NE":
                self._emit("CMP     R3, R4")
                self._emit("FRD     R1")
                self._emit("SHRI    R1, R1, 1")
                self._emit("ANDI    R1, R1, 1")
                self._emit("XORI    R1, R1, 1")
            elif op == "LT":
                self._emit_signed_lt("R1", "R3", "R4")
            elif op == "GT":
                self._emit_signed_lt("R1", "R4", "R3")
            elif op == "LE":
                self._emit_signed_lt("R1", "R4", "R3")
                self._emit("XORI    R1, R1, 1")
            elif op == "GE":
                self._emit_signed_lt("R1", "R3", "R4")
                self._emit("XORI    R1, R1, 1")
            return

        if isinstance(expr, CallExpr):
            self._compile_call(expr)
            return

        if isinstance(expr, IndexGet):
            arr_sz = 0
            if isinstance(expr.base, VarRef):
                arr_sz = self._lookup_slot(expr.base.name).array_size
            self._compile_expr(expr.base)
            self._emit_esp_push("R1")
            self._compile_expr(expr.index)
            if arr_sz > 0:
                self._emit_load_imm("R6", arr_sz)
                self._emit_bounds_check("R1", "R6")
            self._emit_esp_pop("R3")
            self._emit("ADD     R3, R3, R1")
            self._emit("LOAD    R1, R3, 0")
            return

        if isinstance(expr, MatGet):
            self._compile_expr(expr.matrix)
            self._emit_esp_push("R1")
            self._compile_expr(expr.row)
            self._emit_esp_push("R1")
            self._compile_expr(expr.col)
            self._emit_esp_pop("R4")  # row
            self._emit_esp_pop("R3")  # base
            self._emit("LOAD    R7, R3, -2")  # rows
            self._emit("LOAD    R5, R3, -1")  # cols
            self._emit_bounds_check("R4", "R7")
            self._emit_bounds_check("R1", "R5")
            self._emit("MUL     R4, R4, R5")
            self._emit("ADD     R4, R4, R1")
            self._emit("ADD     R3, R3, R4")
            self._emit("LOAD    R1, R3, 0")
            return

        if isinstance(expr, FieldGet):
            layout = self.info.structs[expr.struct_name]
            off = layout.field_offsets[expr.field_name]
            self._compile_expr(expr.base)
            self._emit(f"LOAD    R1, R1, {off}")
            return

        if isinstance(expr, AddrOf):
            slot = self._lookup_slot(expr.name)
            if slot.is_global:
                self._emit_load_imm("R1", slot.offset)
            else:
                self._emit(f"ADDI    R1, R14, {slot.offset}")
            return

        if isinstance(expr, LoadExpr):
            self._compile_expr(expr.addr)
            self._emit("LOAD    R1, R1, 0")
            return

        if isinstance(expr, PopExpr):
            self._emit_ram_load("R3", ADDR_SP_USER)
            self._emit_load_imm("R4", ADDR_USER_STACK_START)
            ok_lbl = self._lbl("pop_ok")
            self._emit("CMP     R3, R4")
            self._emit(f"JNE     {ok_lbl}")
            self._emit_throw_imm(ERR_STACK_UNDERFLOW)
            self._emit_label(ok_lbl)
            self._emit("ADDI    R3, R3, -1")
            self._emit_ram_store("R3", ADDR_SP_USER)
            self._emit("LOAD    R1, R3, 0")
            return

        if isinstance(expr, AllocExpr):
            self._helpers_needed.add("alloc")
            self._compile_expr(expr.words)
            self._emit("MOV     R3, R1")
            self._emit("CALL    __rt_alloc")
            self._emit_check_rt_err()
            return

        if isinstance(expr, StructNew):
            self._helpers_needed.add("alloc")
            layout = self.info.structs[expr.struct_name]
            self._emit_load_imm("R3", layout.size)
            self._emit("CALL    __rt_alloc")
            self._emit_check_rt_err()
            return

        if isinstance(expr, UartExpr):
            if expr.op == "RX_STATUS":
                self._emit("MOVI    R0, 0")
                self._emit("LOAD    R1, R0, 0xFF1")
            elif expr.op == "GETC_POLL":
                poll_lbl = self._lbl("rx_poll")
                self._emit("MOVI    R0, 0")
                self._emit_label(poll_lbl)
                self._emit("LOAD    R1, R0, 0xFF1")
                self._emit("CMPI    R1, 0")
                self._emit(f"JEQ     {poll_lbl}")
                self._emit("LOAD    R1, R0, 0xFF0")
            elif expr.op == "GETC_TRY":
                ready_lbl = self._lbl("rx_ok")
                done_lbl = self._lbl("rx_dn")
                self._emit("MOVI    R0, 0")
                self._emit("LOAD    R1, R0, 0xFF1")
                self._emit("CMPI    R1, 0")
                self._emit(f"JNE     {ready_lbl}")
                self._emit_load_imm("R1", 0xFFFFFFFF)
                self._emit(f"JMP     {done_lbl}")
                self._emit_label(ready_lbl)
                self._emit("LOAD    R1, R0, 0xFF0")
                self._emit_label(done_lbl)
            elif expr.op == "READ_INPUT":
                poll_lbl = self._lbl("in_poll")
                self._emit("MOVI    R0, 0")
                self._emit_label(poll_lbl)
                self._emit("LOAD    R1, R0, 0xFF1")
                self._emit("CMPI    R1, 0")
                self._emit(f"JEQ     {poll_lbl}")
                self._emit("LOAD    R1, R0, 0xFF0")
            return

        if isinstance(expr, CodexOp):
            self._compile_codex_scalar(expr)
            return

        raise LisanCompileError(f"Unsupported scalar expression: {type(expr)!r}")

    def _compile_call(self, expr: CallExpr) -> None:
        layout = self._fns[expr.name]
        # Evaluate all arguments in order and push onto R15 eval stack
        arg_offsets: list[int] = []
        cur_off = 2
        for arg, param in zip(expr.args, layout.fn.params, strict=True):
            arg_offsets.append(cur_off)
            if param.typ.is_hybit():
                self._compile_hybit(arg, "H1")
                self._emit_hpush("H1")
                cur_off += 18
            else:
                self._compile_expr(arg)
                self._emit_esp_push("R1")
                cur_off += 1

        # Reserve new RAM activation frame
        self._emit_ram_load("R3", ADDR_SP_CALL)
        self._emit(f"ADDI    R4, R3, {layout.frame_size}")
        self._emit_load_imm("R5", ADDR_CALL_STACK_END + 1)
        ok_lbl = self._lbl("cf_ok")
        self._emit_signed_lt("R6", "R4", "R5")
        self._emit("CMPI    R6, 0")
        self._emit(f"JNE     {ok_lbl}")
        self._emit_throw_imm(ERR_STACK_OVERFLOW)
        self._emit_label(ok_lbl)

        ret_id = self._next_ret_id
        self._next_ret_id += 1
        ret_lbl = self._lbl("ret_site")
        layout.call_sites.append((ret_id, ret_lbl))

        self._emit("STORE   R14, R3, 0")  # save caller FP
        self._emit_load_imm("R5", ret_id)
        self._emit("STORE   R5, R3, 1")   # save return site ID

        # Pop arguments in reverse order into new frame slots
        for param, off in reversed(list(zip(layout.fn.params, arg_offsets, strict=True))):
            if param.typ.is_hybit():
                self._emit_hpop("H1")
                self._emit(f"ADDI    R6, R3, {off}")
                self._emit_store_hybit_addr("H1", "R6")
            else:
                self._emit_esp_pop("R5")
                self._emit(f"STORE   R5, R3, {off}")

        self._emit("MOV     R14, R3")
        self._emit_ram_store("R4", ADDR_SP_CALL)
        self._emit(f"JMP     {layout.entry_label}")
        self._emit_label(ret_lbl)

    # ── Codex / Hybit expression lowering ───────────────────────────────────

    def _compile_hybit(self, expr: Expr, dst: str) -> None:
        if isinstance(expr, HybitLetterLit):
            mnem = LETTER_MNEMONIC_BY_CHAR[expr.letter]
            self._native_ops.add(mnem)
            self._emit("CZERO   H0")
            self._emit(f"{mnem}")
            if dst != "H0":
                self._emit(f"CMOV    {dst}, H0")
            return
        if isinstance(expr, HybitWordLit):
            self._emit("CZERO   H0")
            for ch in expr.letters:
                mnem = LETTER_MNEMONIC_BY_CHAR[ch]
                self._native_ops.add(mnem)
                self._emit(f"{mnem}")
            if dst != "H0":
                self._emit(f"CMOV    {dst}, H0")
            return
        if isinstance(expr, VarRef):
            slot = self._lookup_slot(expr.name)
            if slot.is_global:
                self._emit_load_imm("R3", slot.offset)
            else:
                self._emit(f"ADDI    R3, R14, {slot.offset}")
            self._emit_load_hybit_addr(dst, "R3")
            return
        if isinstance(expr, CallExpr):
            self._compile_call(expr)
            if dst != "H1":
                self._emit(f"CMOV    {dst}, H1")
            return
        if isinstance(expr, FieldGet):
            layout = self.info.structs[expr.struct_name]
            off = layout.field_offsets[expr.field_name]
            self._compile_expr(expr.base)
            if off:
                self._emit(f"ADDI    R1, R1, {off}")
            self._emit_load_hybit_addr(dst, "R1")
            return
        if isinstance(expr, CodexOp):
            op = expr.op
            if op == "CZERO":
                self._emit(f"CZERO   {dst}")
                return
            if op == "HLOAD_IDX":
                if isinstance(expr.args[0], IntLit) and 1 <= expr.args[0].value <= 28:
                    self._emit(f"HLOAD   {dst}, {expr.args[0].value}")
                else:
                    self._helpers_needed.add("hload_dyn")
                    self._compile_expr(expr.args[0])
                    self._emit("MOV     R3, R1")
                    self._emit("CALL    __rt_hload_dyn")
                    self._emit_check_rt_err()
                    if dst != "H0":
                        self._emit(f"CMOV    {dst}, H0")
                return
            if op == "HCADD":
                self._compile_hybit(expr.args[0], "H1")
                self._emit_hpush("H1")
                self._compile_hybit(expr.args[1], "H2")
                self._emit_hpop("H1")
                self._emit(f"HCADD   {dst}, H1, H2")
                return
            if op == "CSET":
                self._compile_hybit(expr.args[0], dst)
                self._emit_hpush(dst)
                self._compile_expr(expr.args[2])  # value
                self._emit_esp_push("R1")
                if isinstance(expr.args[1], IntLit) and 0 <= expr.args[1].value <= 17:
                    self._emit_esp_pop("R1")
                    self._emit_hpop(dst)
                    self._emit(f"CSET    {dst}, R1, {expr.args[1].value}")
                else:
                    self._compile_expr(expr.args[1])  # idx
                    self._emit("MOV     R3, R1")
                    self._emit_esp_pop("R4")          # value
                    self._emit_hpop("H0")
                    self._helpers_needed.add("cset_dyn")
                    self._emit("CALL    __rt_cset_dyn")
                    self._emit_check_rt_err()
                    if dst != "H0":
                        self._emit(f"CMOV    {dst}, H0")
                return
        raise LisanCompileError(f"Unsupported Hybit expression: {type(expr)!r}")

    def _compile_codex_scalar(self, expr: CodexOp) -> None:
        op = expr.op
        if op == "CGET":
            self._compile_hybit(expr.args[0], "H1")
            if isinstance(expr.args[1], IntLit):
                idx = expr.args[1].value
                if 0 <= idx <= 17:
                    self._emit(f"CGET    R1, H1, {idx}")
                else:
                    self._emit("MOVI    R1, 0")
            else:
                self._emit_hpush("H1")
                self._compile_expr(expr.args[1])
                self._emit("MOV     R3, R1")
                self._emit_hpop("H0")
                self._helpers_needed.add("cget_dyn")
                self._emit("CALL    __rt_cget_dyn")
            return
        if op == "CEQ":
            self._compile_hybit(expr.args[0], "H1")
            self._emit_hpush("H1")
            self._compile_hybit(expr.args[1], "H2")
            self._emit_hpop("H1")
            self._emit("CEQ     H1, H2")
            self._emit("FRD     R1")
            self._emit("SHRI    R1, R1, 1")
            self._emit("ANDI    R1, R1, 1")
            return
        if op == "HGRD":
            # Match hcpu_guard.v HMCL Alternative A1 across both HVM and RTL:
            # guard_pass & (H* == Ka) & (2*H* <= Theta_hat).
            self._compile_hybit(expr.args[0], "H1")
            fail_lbl = self._lbl("hgd_fl")
            done_lbl = self._lbl("hgd_dn")
            self._emit("HGRD    H1")
            self._emit(f"JNGD    {fail_lbl}")
            self._emit("CGET    R3, H1, 17")
            self._emit("CGET    R4, H1, 7")
            self._emit("CMP     R3, R4")
            self._emit(f"JNE     {fail_lbl}")
            self._emit("SHLI    R3, R3, 1")
            self._emit("CTHETA  R4, H1")
            self._emit_signed_lt("R5", "R4", "R3")
            self._emit("CMPI    R5, 0")
            self._emit(f"JNE     {fail_lbl}")
            self._emit("MOVI    R1, 1")
            self._emit(f"JMP     {done_lbl}")
            self._emit_label(fail_lbl)
            self._emit("MOVI    R1, 0")
            self._emit_label(done_lbl)
            return
        if op == "HGRD_ASSERT":
            # Enforce hardware HGRD (G1-G4, T1-T2, ~ovf) AND HMCL Alternative A1
            # (H* == Ka && 2*H* <= Theta_hat) matching rtl/hcpu_guard.v.
            self._compile_hybit(expr.args[0], "H1")
            fail_lbl = self._lbl("grd_fl")
            ok_lbl = self._lbl("grd_ok")
            self._emit("HGRD    H1")
            self._emit(f"JNGD    {fail_lbl}")
            self._emit("CGET    R3, H1, 17")
            self._emit("CGET    R4, H1, 7")
            self._emit("CMP     R3, R4")
            self._emit(f"JNE     {fail_lbl}")
            self._emit("SHLI    R3, R3, 1")
            self._emit("CTHETA  R4, H1")
            self._emit_signed_lt("R5", "R4", "R3")
            self._emit("CMPI    R5, 0")
            self._emit(f"JEQ     {ok_lbl}")
            self._emit_label(fail_lbl)
            self._emit_throw_imm(ERR_GUARD)
            self._emit_label(ok_lbl)
            self._emit("MOVI    R1, 0")
            return
        if op in ("CTHETA", "CU", "CRHO", "CMOD4", "HNRM2", "HCRC"):
            self._compile_hybit(expr.args[0], "H1")
            self._emit(f"{op:<7s} R1, H1")
            return
        if op in ("HDIST", "HDOT"):
            self._compile_hybit(expr.args[0], "H1")
            self._emit_hpush("H1")
            self._compile_hybit(expr.args[1], "H2")
            self._emit_hpop("H1")
            self._emit(f"{op:<7s} R1, H1, H2")
            return
        if op == "HPACK":
            self._compile_hybit(expr.args[0], "H1")
            if isinstance(expr.args[1], IntLit):
                widx = expr.args[1].value
                if 0 <= widx <= 2:
                    self._emit(f"HPACK   R1, H1, R{widx}")
                else:
                    self._emit("MOVI    R1, 0")
            else:
                self._emit_hpush("H1")
                self._compile_expr(expr.args[1])
                self._emit_hpop("H1")
                l1 = self._lbl("hp_1")
                l2 = self._lbl("hp_2")
                ld = self._lbl("hp_dn")
                self._emit("CMPI    R1, 0")
                self._emit(f"JNE     {l1}")
                self._emit("HPACK   R1, H1, R0")
                self._emit(f"JMP     {ld}")
                self._emit_label(l1)
                self._emit("CMPI    R1, 1")
                self._emit(f"JNE     {l2}")
                self._emit("HPACK   R1, H1, R1")
                self._emit(f"JMP     {ld}")
                self._emit_label(l2)
                self._emit("CMPI    R1, 2")
                self._emit("MOVI    R1, 0")
                self._emit(f"JNE     {ld}")
                self._emit("HPACK   R1, H1, R2")
                self._emit_label(ld)
            return
        raise LisanCompileError(f"Unsupported scalar codex op: {op}")

    # ── On-demand Runtime Intrinsics ────────────────────────────────────────

    def _emit_helper(self, name: str) -> None:
        if name == "throw":
            self._emit_label("__rt_throw")
            # R4 = error code
            self._emit_ram_store("R4", ADDR_ERR_CODE)
            self._emit_ram_load("R3", ADDR_TRY_DEPTH)
            self._emit("CMPI    R3, 0")
            has_lbl = self._lbl("thr_h")
            self._emit(f"JNE     {has_lbl}")
            self._emit("HALT")
            self._emit_label(has_lbl)
            self._emit("ADDI    R3, R3, -1")
            self._emit_ram_store("R3", ADDR_TRY_DEPTH)
            self._emit("SHLI    R5, R3, 2")
            self._emit(f"ADDI    R5, R5, {ADDR_TRY_STACK}")
            self._emit("LOAD    R2, R5, 0")   # handler id
            self._emit("LOAD    R14, R5, 1")  # saved fp
            self._emit("LOAD    R6, R5, 2")   # saved sp_call
            self._emit_ram_store("R6", ADDR_SP_CALL)
            self._emit("LOAD    R15, R5, 3")  # saved esp
            if self._try_handlers:
                self._emit("JMP     __rt_catch_dispatch")
            else:
                self._emit("HALT")

        elif name == "divmod":
            # Input: R3 = dividend, R4 = divisor. Output: R1 = quot, R2 = rem, R4 = err (0=ok).
            self._emit_label("__rt_divmod")
            nz_lbl = self._lbl("dv_nz")
            self._emit("CMPI    R4, 0")
            self._emit(f"JNE     {nz_lbl}")
            self._emit_load_imm("R4", ERR_DIV_ZERO)
            self._emit("RET")
            self._emit_label(nz_lbl)
            # Extract signs
            self._emit("SHRI    R10, R3, 31")  # sign_a
            self._emit("SHRI    R11, R4, 31")  # sign_b
            self._emit("MOV     R5, R3")
            s_a_ok = self._lbl("dv_sa")
            self._emit("CMPI    R10, 0")
            self._emit(f"JEQ     {s_a_ok}")
            self._emit("MOVI    R12, 0")
            self._emit("SUB     R5, R12, R5")
            self._emit_label(s_a_ok)
            self._emit("MOV     R6, R4")
            s_b_ok = self._lbl("dv_sb")
            self._emit("CMPI    R11, 0")
            self._emit(f"JEQ     {s_b_ok}")
            self._emit("MOVI    R12, 0")
            self._emit("SUB     R6, R12, R6")
            self._emit_label(s_b_ok)
            # Unsigned 32-bit binary long division: R5 / R6 -> R9 (q), R8 (r)
            self._emit("MOVI    R8, 0")
            self._emit("MOVI    R9, 0")
            self._emit("MOVI    R7, 32")
            loop_lbl = self._lbl("dv_lp")
            ge_lbl = self._lbl("dv_ge")
            lt_lbl = self._lbl("dv_lt")
            same_lbl = self._lbl("dv_sm")
            self._emit_label(loop_lbl)
            self._emit("SHRI    R12, R5, 31")
            self._emit("SHLI    R5, R5, 1")
            self._emit("SHLI    R8, R8, 1")
            self._emit("OR      R8, R8, R12")
            self._emit("SHLI    R9, R9, 1")
            # Unsigned compare R8 >= R6
            self._emit("XOR     R12, R8, R6")
            self._emit("SHRI    R12, R12, 31")
            self._emit("CMPI    R12, 0")
            self._emit(f"JEQ     {same_lbl}")
            self._emit("SHRI    R12, R8, 31")
            self._emit("CMPI    R12, 0")
            self._emit(f"JEQ     {lt_lbl}")
            self._emit(f"JMP     {ge_lbl}")
            self._emit_label(same_lbl)
            self._emit("SUB     R12, R8, R6")
            self._emit("SHRI    R12, R12, 31")
            self._emit("CMPI    R12, 0")
            self._emit(f"JNE     {lt_lbl}")
            self._emit_label(ge_lbl)
            self._emit("SUB     R8, R8, R6")
            self._emit("ORI     R9, R9, 1")
            self._emit_label(lt_lbl)
            self._emit("ADDI    R7, R7, -1")
            self._emit("CMPI    R7, 0")
            self._emit(f"JNE     {loop_lbl}")
            # Apply signs
            self._emit("XOR     R12, R10, R11")
            q_ok = self._lbl("dv_qok")
            self._emit("CMPI    R12, 0")
            self._emit(f"JEQ     {q_ok}")
            self._emit("MOVI    R12, 0")
            self._emit("SUB     R9, R12, R9")
            self._emit_label(q_ok)
            r_ok = self._lbl("dv_rok")
            self._emit("CMPI    R10, 0")
            self._emit(f"JEQ     {r_ok}")
            self._emit("MOVI    R12, 0")
            self._emit("SUB     R8, R12, R8")
            self._emit_label(r_ok)
            self._emit("MOV     R1, R9")
            self._emit("MOV     R2, R8")
            self._emit("MOVI    R4, 0")
            self._emit("RET")

        elif name == "alloc":
            # Input: R3 = words requested. Output: R1 = pointer, R4 = err (0=ok).
            self._emit_label("__rt_alloc")
            pos_lbl = self._lbl("al_pos")
            self._emit("CMPI    R3, 1")
            self._emit("FRD     R5")
            self._emit("SHRI    R5, R5, 3")
            self._emit("ANDI    R5, R5, 1")
            self._emit("CMPI    R5, 0")
            self._emit(f"JEQ     {pos_lbl}")
            self._emit("MOVI    R3, 1")
            self._emit_label(pos_lbl)
            # Search free list first-fit: R5 = prev, R6 = cur
            self._emit("MOVI    R5, 0")
            self._emit_ram_load("R6", ADDR_FREE_HEAD)
            fl_lp = self._lbl("al_fl")
            fl_next = self._lbl("al_nx")
            fl_bump = self._lbl("al_bm")
            fl_found = self._lbl("al_fd")
            fl_rm_hd = self._lbl("al_rh")
            fl_zero = self._lbl("al_zr")
            fl_zdone = self._lbl("al_zd")
            self._emit_label(fl_lp)
            self._emit("CMPI    R6, 0")
            self._emit_jeq_far(fl_bump)
            self._emit("LOAD    R7, R6, -2")  # blk_size
            self._emit("LOAD    R8, R6, -1")  # blk_next
            self._emit_signed_lt("R9", "R7", "R3")
            self._emit("CMPI    R9, 0")
            self._emit(f"JEQ     {fl_found}")
            self._emit("MOV     R5, R6")
            self._emit("MOV     R6, R8")
            self._emit(f"JMP     {fl_lp}")
            self._emit_label(fl_found)
            self._emit("CMPI    R5, 0")
            self._emit(f"JEQ     {fl_rm_hd}")
            self._emit("STORE   R8, R5, -1")
            self._emit(f"JMP     {fl_next}")
            self._emit_label(fl_rm_hd)
            self._emit_ram_store("R8", ADDR_FREE_HEAD)
            self._emit_label(fl_next)
            self._emit("MOV     R1, R6")
            self._emit(f"JMP     {fl_zero}")
            # Bump allocate from HEAP_TOP
            self._emit_label(fl_bump)
            self._emit_ram_load("R6", ADDR_HEAP_TOP)
            self._emit("ADDI    R7, R6, 2")
            self._emit("ADD     R8, R7, R3")
            self._emit("ADDI    R8, R8, -1")  # last word addr
            self._emit_load_imm("R9", ADDR_HEAP_END + 1)
            self._emit_signed_lt("R10", "R8", "R9")
            ok_lbl = self._lbl("al_ok")
            self._emit("CMPI    R10, 0")
            self._emit(f"JNE     {ok_lbl}")
            self._emit_load_imm("R4", ERR_OOM)
            self._emit("RET")
            self._emit_label(ok_lbl)
            self._emit("STORE   R3, R6, 0")
            self._emit("MOVI    R9, 0")
            self._emit("STORE   R9, R6, 1")
            self._emit("ADDI    R8, R8, 1")
            self._emit_ram_store("R8", ADDR_HEAP_TOP)
            self._emit("MOV     R1, R7")
            # Zero-initialize payload
            self._emit_label(fl_zero)
            self._emit("MOV     R7, R1")
            self._emit("MOV     R8, R3")
            self._emit("MOVI    R9, 0")
            self._emit_label(fl_zdone)
            fl_zout = self._lbl("al_zo")
            self._emit("CMPI    R8, 0")
            self._emit(f"JEQ     {fl_zout}")
            self._emit("STORE   R9, R7, 0")
            self._emit("ADDI    R7, R7, 1")
            self._emit("ADDI    R8, R8, -1")
            self._emit(f"JMP     {fl_zdone}")
            self._emit_label(fl_zout)
            self._emit("MOVI    R4, 0")
            self._emit("RET")

        elif name == "free":
            self._emit_label("__rt_free")
            done_lbl = self._lbl("fr_dn")
            self._emit("CMPI    R3, 0")
            self._emit(f"JEQ     {done_lbl}")
            self._emit_ram_load("R5", ADDR_FREE_HEAD)
            self._emit("STORE   R5, R3, -1")
            self._emit_ram_store("R3", ADDR_FREE_HEAD)
            self._emit_label(done_lbl)
            self._emit("RET")

        elif name == "emits_dyn":
            self._emit_label("__rt_emits_dyn")
            lp = self._lbl("em_lp")
            dn = self._lbl("em_dn")
            self._emit("MOVI    R5, 0")
            self._emit_ram_store("R5", ADDR_SCRATCH_EMIT + 1)
            self._emit_label(lp)
            self._emit("LOAD    R5, R3, 0")
            self._emit("CMPI    R5, 0")
            self._emit(f"JEQ     {dn}")
            self._emit("ANDI    R5, R5, 0xFF")
            self._emit_ram_store("R5", ADDR_SCRATCH_EMIT)
            self._emit(f"EMITS   {ADDR_SCRATCH_EMIT}")
            self._emit("ADDI    R3, R3, 1")
            self._emit(f"JMP     {lp}")
            self._emit_label(dn)
            self._emit("RET")

        elif name == "hload_dyn":
            # Input: R3 = 1..28. Output: H0, R4 = err (0=ok).
            self._emit_label("__rt_hload_dyn")
            for idx in range(1, 29):
                nx = self._lbl(f"hl_{idx}")
                self._emit(f"CMPI    R3, {idx}")
                self._emit(f"JNE     {nx}")
                self._emit(f"HLOAD   H0, {idx}")
                self._emit("MOVI    R4, 0")
                self._emit("RET")
                self._emit_label(nx)
            self._emit_load_imm("R4", ERR_CODEX_RANGE)
            self._emit("RET")

        elif name == "cget_dyn":
            # Input: H0, R3 = 0..17. Output: R1.
            self._emit_label("__rt_cget_dyn")
            for idx in range(18):
                nx = self._lbl(f"cg_{idx}")
                self._emit(f"CMPI    R3, {idx}")
                self._emit(f"JNE     {nx}")
                self._emit(f"CGET    R1, H0, {idx}")
                self._emit("RET")
                self._emit_label(nx)
            self._emit("MOVI    R1, 0")
            self._emit("RET")

        elif name == "cset_dyn":
            # Input: H0, R3 = 0..17, R4 = value. Output: H0, R4 = err (0=ok).
            self._emit_label("__rt_cset_dyn")
            for idx in range(18):
                nx = self._lbl(f"cs_{idx}")
                self._emit(f"CMPI    R3, {idx}")
                self._emit(f"JNE     {nx}")
                self._emit(f"CSET    H0, R4, {idx}")
                self._emit("MOVI    R4, 0")
                self._emit("RET")
                self._emit_label(nx)
            self._emit_load_imm("R4", ERR_COMP_RANGE)
            self._emit("RET")


def compile_program_to_hisa(info: SemanticInfo) -> CompiledLisanProgram:
    """Compile a semantically validated Hijaiyyah program into H-ISA words."""
    return _Compiler(info).compile()


def format_native_letter_index(ch: str) -> int:
    """Helper re-export for tests verifying letter opcode mapping."""
    return letter_to_master_index(ch)
