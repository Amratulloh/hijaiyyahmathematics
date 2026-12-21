"""Reference AST evaluator for the 28-letter Hijaiyyah programming language.

Supports two exact execution modes:
- ``mode="hardware"`` (default): 32-bit two's-complement / unsigned word wrap,
  4,096-word Data RAM (``0x000..0xEFF`` user + ``0xFE0..0xFFF`` MMIO), 8-bit
  per-lane Hybit hardware semantics with sticky overflow matching ``hcpu_execute.v``,
  and simulated UART RX queue — ensuring **exact bit-for-bit parity** with
  ``HISAMachine`` (HVM), HCPU RTL, and Tang Nano 20K FPGA.
- ``mode="abstract"``: Unbounded mathematical integers (``Z``) and unbounded
  abstract RAM/counters — used for the constructive Turing-completeness proof
  (2-counter Minsky machine with unbounded abstract counters).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple

from hijaiyyah.algebra.vektronometry import norm2
from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.core.guards import compute_U, guard_check
from hijaiyyah.hisab.serialize import (
    _compute_guard_status,
    _nibble_pack,
    serialize_letter,
)
from hijaiyyah.lisan.alphabet import (
    ERR_BOUNDS,
    ERR_CODEX_RANGE,
    ERR_COMP_RANGE,
    ERR_DIV_ZERO,
    ERR_GUARD,
    ERR_OOM,
    ERR_STACK_UNDERFLOW,
    canonical_vector,
    canonical_word_vector,
    master_index_to_letter,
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
from hijaiyyah.lisan.semantic import SemanticInfo

_U32_MASK = 0xFFFFFFFF
_I32_SIGN = 0x80000000
_RAM_LIMIT = 0xF00
_STATIC_START = 0x040
_HEAP_START = 0x900
_HEAP_END = 0xEFF
_RX_DATA_ADDR = 0xFF0
_RX_STATUS_ADDR = 0xFF1
_TX_STATUS_ADDR = 0xFF2


def _u32(v: int) -> int:
    return v & _U32_MASK


def _s32(v: int) -> int:
    u = v & _U32_MASK
    return u - 0x100000000 if (u & _I32_SIGN) else u


class LisanRuntimeError(HijaiyyahError):
    """Uncaught runtime error raised during evaluation."""

    def __init__(self, code: int, message: str = "") -> None:
        self.code = code
        super().__init__(f"Runtime error {code}: {message}" if message else f"Runtime error {code}")


class _BreakSignal(Exception):
    pass


class _ContinueSignal(Exception):
    pass


class _ReturnSignal(Exception):
    def __init__(self, value: Any) -> None:
        self.value = value


class _HaltSignal(Exception):
    def __init__(self, exit_code: int) -> None:
        self.exit_code = exit_code


class _ThrowSignal(Exception):
    def __init__(self, code: int) -> None:
        self.code = code


@dataclass
class _HybitVal:
    vec: Tuple[int, ...]
    ovf: bool = False


@dataclass
class EvalResult:
    """Observable output of running a Hijaiyyah program in the reference evaluator."""

    prints: List[int] = field(default_factory=list)
    chars: List[int] = field(default_factory=list)
    halted: bool = False
    exit_code: int = 0
    steps: int = 0
    max_recursion_depth: int = 0
    memory: Dict[int, int] = field(default_factory=dict)
    uart: bytearray = field(default_factory=bytearray)
    print_spans: list[tuple[int, int]] = field(default_factory=list)

    def emit_byte(self, value: int) -> None:
        self.chars.append(value)
        self.uart.append(value)

    def emit_int(self, value: int) -> None:
        self.prints.append(value)
        start = len(self.uart)
        self.uart.extend(f"{value}\n".encode("ascii"))
        self.print_spans.append((start, len(self.uart)))

    @property
    def text(self) -> str:
        return bytes(self.chars).decode("latin-1")


class LisanEvaluator:
    """Dual-mode reference evaluator (``hardware`` 32-bit vs ``abstract`` unbounded)."""

    def __init__(
        self,
        info: SemanticInfo,
        *,
        mode: str = "hardware",
        rx_input: Sequence[int] = (),
        max_steps: int = 2_000_000,
    ) -> None:
        if mode not in ("hardware", "abstract"):
            raise ValueError(f"mode must be 'hardware' or 'abstract', got {mode!r}")
        self.info = info
        self.mode = mode
        self.hw = mode == "hardware"
        self.max_steps = max_steps
        self.rx_queue: list[int] = [b & 0xFF for b in rx_input]

        self.memory: dict[int, int] = {}
        self._static_ptr = _STATIC_START
        self._call_sp = 0x400
        self._heap_top = _HEAP_START
        self._free_head = 0
        self._stack: list[int] = []
        self._strings: dict[str, int] = {}
        self._global_addrs: dict[str, int] = {}
        self._global_vals: dict[str, Any] = {}
        self._global_meta: dict[str, Tuple[int, int]] = {}  # name -> (rows, cols)
        self._scopes: list[dict[str, Any]] = []
        self._scope_addrs: list[dict[str, int]] = []
        self._scope_meta: list[dict[str, Tuple[int, int]]] = []
        self._result = EvalResult()
        self._rec_depth = 0

    def _norm_int(self, v: int) -> int:
        return _u32(v) if self.hw else int(v)

    def _signed_int(self, v: int) -> int:
        return _s32(v) if self.hw else int(v)

    def _tick(self) -> None:
        self._result.steps += 1
        if self._result.steps > self.max_steps:
            raise LisanRuntimeError(99, f"Exceeded max_steps={self.max_steps}")

    def _intern_string(self, s: str) -> int:
        if s in self._strings:
            return self._strings[s]
        addr = self._static_ptr
        for i, ch in enumerate(s):
            self.memory[addr + i] = ord(ch)
        self.memory[addr + len(s)] = 0
        self._static_ptr += len(s) + 1
        self._strings[s] = addr
        return addr

    def _mem_read(self, addr: int) -> int:
        if self.hw:
            a = addr & 0xFFF
            if a == _RX_STATUS_ADDR:
                return 1 if self.rx_queue else 0
            if a == _RX_DATA_ADDR:
                return self.rx_queue.pop(0) if self.rx_queue else 0
            if a == _TX_STATUS_ADDR:
                return 0
            return _u32(self.memory.get(a, 0))
        return int(self.memory.get(addr, 0))

    def _mem_write(self, addr: int, value: int) -> None:
        if self.hw:
            a = addr & 0xFFF
            if a >= 0xFE0:
                return
            self.memory[a] = _u32(value)
        else:
            self.memory[addr] = int(value)

    def _heap_alloc(self, words: int) -> int:
        if words <= 0:
            words = 1
        if self.hw:
            # Free-list first-fit reuse matching compiler runtime
            prev = 0
            cur = self._free_head
            while cur != 0:
                blk_size = self._mem_read(cur - 2)
                blk_next = self._mem_read(cur - 1)
                if blk_size >= words:
                    if prev == 0:
                        self._free_head = blk_next
                    else:
                        self._mem_write(prev - 1, blk_next)
                    for i in range(words):
                        self._mem_write(cur + i, 0)
                    return cur
                prev = cur
                cur = blk_next
            header_addr = self._heap_top
            if header_addr + 2 + words - 1 > _HEAP_END:
                raise _ThrowSignal(ERR_OOM)
            self._mem_write(header_addr, words)
            self._mem_write(header_addr + 1, 0)
            ptr = header_addr + 2
            self._heap_top = ptr + words
            for i in range(words):
                self._mem_write(ptr + i, 0)
            return ptr
        # Abstract unbounded heap
        ptr = self._heap_top
        self._heap_top += words
        for i in range(words):
            self.memory[ptr + i] = 0
        return ptr

    def _heap_free(self, ptr: int) -> None:
        if ptr <= 0 or not self.hw:
            return
        self._mem_write(ptr - 1, self._free_head)
        self._free_head = ptr

    def _push_scope(self) -> int:
        saved = self._call_sp
        self._scopes.append({})
        self._scope_addrs.append({})
        self._scope_meta.append({})
        return saved

    def _pop_scope(self, saved_sp: int) -> None:
        self._scopes.pop()
        self._scope_addrs.pop()
        self._scope_meta.pop()
        self._call_sp = saved_sp

    def _define_local(self, name: str, val: Any) -> None:
        if isinstance(val, _HybitVal):
            addr = self._call_sp
            self._call_sp += 18
            for i in range(18):
                self._mem_write(addr + i, val.vec[i])
            self._scope_addrs[-1][name] = addr
            self._scopes[-1][name] = val
        else:
            addr = self._call_sp
            self._call_sp += 1
            norm = self._norm_int(int(val))
            self._mem_write(addr, norm)
            self._scope_addrs[-1][name] = addr
            self._scopes[-1][name] = norm

    def _lookup_array_size(self, name: str) -> int:
        for meta in reversed(self._scope_meta):
            if name in meta:
                rows, cols = meta[name]
                return cols if rows == 1 else 0
        if name in self._global_meta:
            rows, cols = self._global_meta[name]
            return cols if rows == 1 else 0
        return 0

    def _get_var(self, name: str) -> Any:
        for scope, s_addr, s_meta in reversed(
            list(zip(self._scopes, self._scope_addrs, self._scope_meta, strict=True))
        ):
            if name in scope:
                val = scope[name]
                if isinstance(val, _HybitVal):
                    return val
                if name in s_addr and name not in s_meta:
                    return self._mem_read(s_addr[name])
                return val
        if name in self._global_vals:
            val = self._global_vals[name]
            if isinstance(val, _HybitVal):
                return val
            if name in self._global_addrs and name not in self._global_meta:
                return self._mem_read(self._global_addrs[name])
            return val
        raise LisanRuntimeError(98, f"Unbound variable '{name}'")

    def _set_var(self, name: str, value: Any) -> None:
        for scope, s_addr in reversed(list(zip(self._scopes, self._scope_addrs, strict=True))):
            if name in scope:
                scope[name] = value
                if name in s_addr:
                    addr = s_addr[name]
                    if isinstance(value, _HybitVal):
                        for i in range(18):
                            self._mem_write(addr + i, value.vec[i])
                    else:
                        self._mem_write(addr, int(value))
                return
        self._global_vals[name] = value
        if name in self._global_addrs:
            addr = self._global_addrs[name]
            if isinstance(value, _HybitVal):
                for i in range(18):
                    self._mem_write(addr + i, value.vec[i])
            else:
                self._mem_write(addr, int(value))

    def _addr_of(self, name: str) -> int:
        for s_addr in reversed(self._scope_addrs):
            if name in s_addr:
                return s_addr[name]
        if name in self._global_addrs:
            return self._global_addrs[name]
        raise LisanRuntimeError(97, f"No RAM address for '{name}'")

    def run(self) -> EvalResult:
        prog = self.info.linked_program
        try:
            for g in prog.globals:
                self._exec_global(g)
            for s in prog.body:
                self._exec_stmt(s)
        except _HaltSignal as h:
            self._result.halted = True
            self._result.exit_code = self._norm_int(h.exit_code)
        except _ThrowSignal as t:
            self._result.halted = True
            self._result.exit_code = self._norm_int(t.code)
        else:
            self._result.halted = True
            self._result.exit_code = 0
        self._result.memory = dict(self.memory)
        return self._result

    def _exec_global(self, stmt: ConstDecl | VarDecl | ArrayDecl | MatrixDecl) -> None:
        if isinstance(stmt, (ConstDecl, VarDecl)):
            val = self._eval_expr(stmt.init)
            if isinstance(val, _HybitVal):
                addr = self._static_ptr
                self._static_ptr += 18
                for i in range(18):
                    self._mem_write(addr + i, val.vec[i])
                self._global_addrs[stmt.name] = addr
                self._global_vals[stmt.name] = val
            else:
                addr = self._static_ptr
                self._static_ptr += 1
                self._mem_write(addr, int(val))
                self._global_addrs[stmt.name] = addr
                self._global_vals[stmt.name] = self._norm_int(int(val))
        elif isinstance(stmt, ArrayDecl):
            addr = self._static_ptr
            for i in range(stmt.size):
                self._mem_write(addr + i, 0)
            self._static_ptr += stmt.size
            self._global_addrs[stmt.name] = addr
            self._global_vals[stmt.name] = addr
            self._global_meta[stmt.name] = (1, stmt.size)
        elif isinstance(stmt, MatrixDecl):
            total = stmt.rows * stmt.cols
            addr = self._static_ptr
            self._mem_write(addr, stmt.cols)  # store stride header at base-1? Keep cols metadata!
            # Layout: base = addr, stores [rows, cols, data[0..rows*cols-1]] -> ptr = addr + 2
            self._mem_write(addr, stmt.rows)
            self._mem_write(addr + 1, stmt.cols)
            for i in range(total):
                self._mem_write(addr + 2 + i, 0)
            ptr = addr + 2
            self._static_ptr += 2 + total
            self._global_addrs[stmt.name] = ptr
            self._global_vals[stmt.name] = ptr
            self._global_meta[stmt.name] = (stmt.rows, stmt.cols)

    def _exec_local_container(self, stmt: ArrayDecl | MatrixDecl) -> None:
        if isinstance(stmt, ArrayDecl):
            addr = self._call_sp
            for i in range(stmt.size):
                self._mem_write(addr + i, 0)
            self._call_sp += stmt.size
            self._scope_addrs[-1][stmt.name] = addr
            self._scopes[-1][stmt.name] = addr
            self._scope_meta[-1][stmt.name] = (1, stmt.size)
        else:
            total = stmt.rows * stmt.cols
            addr = self._call_sp
            self._mem_write(addr, stmt.rows)
            self._mem_write(addr + 1, stmt.cols)
            for i in range(total):
                self._mem_write(addr + 2 + i, 0)
            ptr = addr + 2
            self._call_sp += 2 + total
            self._scope_addrs[-1][stmt.name] = ptr
            self._scopes[-1][stmt.name] = ptr
            self._scope_meta[-1][stmt.name] = (stmt.rows, stmt.cols)

    def _exec_stmt(self, stmt: Stmt) -> None:
        self._tick()
        if isinstance(stmt, (ConstDecl, VarDecl)):
            val = self._eval_expr(stmt.init)
            if self._scopes:
                self._define_local(stmt.name, val)
            else:
                self._exec_global(stmt)
            return
        if isinstance(stmt, (ArrayDecl, MatrixDecl)):
            if self._scopes:
                self._exec_local_container(stmt)
            else:
                self._exec_global(stmt)
            return
        if isinstance(stmt, AssignStmt):
            val = self._eval_expr(stmt.value)
            norm = val if isinstance(val, _HybitVal) else self._norm_int(int(val))
            self._set_var(stmt.name, norm)
            return
        if isinstance(stmt, IndexAssignStmt):
            base = int(self._eval_expr(stmt.base))
            idx = self._signed_int(int(self._eval_expr(stmt.index)))
            val = int(self._eval_expr(stmt.value))
            if isinstance(stmt.base, VarRef):
                arr_sz = self._lookup_array_size(stmt.base.name)
                if arr_sz > 0 and not (0 <= idx < arr_sz):
                    raise _ThrowSignal(ERR_BOUNDS)
            self._mem_write(base + idx, val)
            return
        if isinstance(stmt, MatAssignStmt):
            base = int(self._eval_expr(stmt.matrix))
            row = self._signed_int(int(self._eval_expr(stmt.row)))
            col = self._signed_int(int(self._eval_expr(stmt.col)))
            val = int(self._eval_expr(stmt.value))
            rows = self._signed_int(self._mem_read(base - 2))
            cols = self._signed_int(self._mem_read(base - 1))
            if not (0 <= row < rows and 0 <= col < cols):
                raise _ThrowSignal(ERR_BOUNDS)
            self._mem_write(base + row * cols + col, val)
            return
        if isinstance(stmt, FieldAssignStmt):
            base = int(self._get_var(stmt.base_name))
            layout = self.info.structs[stmt.struct_name]
            off = layout.field_offsets[stmt.field_name]
            val = self._eval_expr(stmt.value)
            if isinstance(val, _HybitVal):
                for i in range(18):
                    self._mem_write(base + off + i, val.vec[i])
            else:
                self._mem_write(base + off, int(val))
            return
        if isinstance(stmt, IfStmt):
            cond = int(self._eval_expr(stmt.cond))
            body = stmt.then_body if cond != 0 else stmt.else_body
            saved = self._push_scope()
            try:
                for s in body:
                    self._exec_stmt(s)
            finally:
                self._pop_scope(saved)
            return
        if isinstance(stmt, WhileStmt):
            while int(self._eval_expr(stmt.cond)) != 0:
                self._tick()
                saved = self._push_scope()
                try:
                    for s in stmt.body:
                        self._exec_stmt(s)
                except _BreakSignal:
                    break
                except _ContinueSignal:
                    continue
                finally:
                    self._pop_scope(saved)
            return
        if isinstance(stmt, ForStmt):
            saved = self._push_scope()
            try:
                self._exec_stmt(stmt.init)
                while int(self._eval_expr(stmt.cond)) != 0:
                    self._tick()
                    body_saved = self._push_scope()
                    try:
                        for s in stmt.body:
                            self._exec_stmt(s)
                    except _BreakSignal:
                        break
                    except _ContinueSignal:
                        pass
                    finally:
                        self._pop_scope(body_saved)
                    self._exec_stmt(stmt.step)
            finally:
                self._pop_scope(saved)
            return
        if isinstance(stmt, BreakStmt):
            raise _BreakSignal()
        if isinstance(stmt, ContinueStmt):
            raise _ContinueSignal()
        if isinstance(stmt, ReturnStmt):
            val = None if stmt.value is None else self._eval_expr(stmt.value)
            raise _ReturnSignal(val)
        if isinstance(stmt, ExprStmt):
            self._eval_expr(stmt.expr)
            return
        if isinstance(stmt, StoreStmt):
            addr = int(self._eval_expr(stmt.addr))
            val = int(self._eval_expr(stmt.value))
            self._mem_write(addr, val)
            return
        if isinstance(stmt, PushStmt):
            val = self._norm_int(int(self._eval_expr(stmt.value)))
            self._stack.append(val)
            return
        if isinstance(stmt, FreeStmt):
            ptr = int(self._eval_expr(stmt.ptr))
            self._heap_free(ptr)
            return
        if isinstance(stmt, PrintIntStmt):
            val = self._norm_int(int(self._eval_expr(stmt.value)))
            self._result.emit_int(val)
            return
        if isinstance(stmt, PrintStrStmt):
            ptr = int(self._eval_expr(stmt.value))
            limit = 4096
            count = 0
            while count < limit:
                ch = self._mem_read(ptr + count)
                if ch == 0:
                    break
                self._result.emit_byte(ch & 0xFF)
                count += 1
            return
        if isinstance(stmt, UartPutcStmt):
            ch = int(self._eval_expr(stmt.byte)) & 0xFF
            if ch != 0:
                self._result.emit_byte(ch)
            return
        if isinstance(stmt, TryCatchStmt):
            try_saved = self._push_scope()
            try:
                for s in stmt.try_body:
                    self._exec_stmt(s)
            except _ThrowSignal as exc:
                self._pop_scope(try_saved)
                catch_saved = self._push_scope()
                self._define_local(stmt.err_name, self._norm_int(exc.code))
                try:
                    for s in stmt.catch_body:
                        self._exec_stmt(s)
                finally:
                    self._pop_scope(catch_saved)
                return
            self._pop_scope(try_saved)
            return
        if isinstance(stmt, ThrowStmt):
            code = int(self._eval_expr(stmt.code))
            raise _ThrowSignal(code)
        if isinstance(stmt, HaltStmt):
            code = int(self._eval_expr(stmt.exit_code))
            raise _HaltSignal(code)
        raise LisanRuntimeError(96, f"Unsupported statement {type(stmt)!r}")

    def _eval_call(self, fn: FnDef, args: Sequence[Any]) -> Any:
        self._rec_depth += 1
        if self._rec_depth > self._result.max_recursion_depth:
            self._result.max_recursion_depth = self._rec_depth
        saved = self._push_scope()
        for param, val in zip(fn.params, args, strict=True):
            self._define_local(param.name, val)
        try:
            for s in fn.body:
                self._exec_stmt(s)
            return 0
        except _ReturnSignal as ret:
            return ret.value
        finally:
            self._pop_scope(saved)
            self._rec_depth -= 1

    def _eval_expr(self, expr: Expr) -> Any:
        self._tick()
        if isinstance(expr, IntLit):
            return self._norm_int(expr.value)
        if isinstance(expr, BoolLit):
            return 1 if expr.value else 0
        if isinstance(expr, StrLit):
            return self._intern_string(expr.value)
        if isinstance(expr, HybitLetterLit):
            return _HybitVal(canonical_vector(expr.letter), ovf=False)
        if isinstance(expr, HybitWordLit):
            raw = canonical_word_vector(expr.letters)
            if self.hw:
                ovf = any(c > 0xFF for c in raw)
                return _HybitVal(tuple(c & 0xFF for c in raw), ovf=ovf)
            return _HybitVal(raw, ovf=False)
        if isinstance(expr, VarRef):
            return self._get_var(expr.name)
        if isinstance(expr, UnaryOp):
            v = int(self._eval_expr(expr.operand))
            if expr.op == "NEG":
                return self._norm_int(-v)
            if expr.op == "BIT_NOT":
                return self._norm_int(~v)
            if expr.op == "LOG_NOT":
                return 1 if v == 0 else 0
            raise LisanRuntimeError(95, f"Unknown unary op {expr.op}")
        if isinstance(expr, BinaryOp):
            if expr.op == "LOG_AND":
                lv = int(self._eval_expr(expr.left))
                if lv == 0:
                    return 0
                rv = int(self._eval_expr(expr.right))
                return 1 if rv != 0 else 0
            if expr.op == "LOG_OR":
                lv = int(self._eval_expr(expr.left))
                if lv != 0:
                    return 1
                rv = int(self._eval_expr(expr.right))
                return 1 if rv != 0 else 0

            lv = int(self._eval_expr(expr.left))
            rv = int(self._eval_expr(expr.right))
            sl, sr = self._signed_int(lv), self._signed_int(rv)
            if expr.op == "ADD":
                return self._norm_int(lv + rv)
            if expr.op == "SUB":
                return self._norm_int(lv - rv)
            if expr.op == "MUL":
                return self._norm_int(lv * rv)
            if expr.op == "DIV":
                if sr == 0:
                    raise _ThrowSignal(ERR_DIV_ZERO)
                # Truncate toward zero matching H-ISA __rt_divmod
                q = abs(sl) // abs(sr)
                if (sl < 0) ^ (sr < 0):
                    q = -q
                return self._norm_int(q)
            if expr.op == "MOD":
                if sr == 0:
                    raise _ThrowSignal(ERR_DIV_ZERO)
                r = abs(sl) % abs(sr)
                if sl < 0:
                    r = -r
                return self._norm_int(r)
            if expr.op == "BIT_AND":
                return self._norm_int(lv & rv)
            if expr.op == "BIT_OR":
                return self._norm_int(lv | rv)
            if expr.op == "BIT_XOR":
                return self._norm_int(lv ^ rv)
            if expr.op == "SHL":
                sh = (rv & 0x1F) if self.hw else rv
                return self._norm_int(lv << sh)
            if expr.op == "SHR":
                sh = (rv & 0x1F) if self.hw else rv
                return (self._norm_int(lv)) >> sh
            if expr.op == "EQ":
                return 1 if self._norm_int(lv) == self._norm_int(rv) else 0
            if expr.op == "NE":
                return 1 if self._norm_int(lv) != self._norm_int(rv) else 0
            if expr.op == "LT":
                return 1 if sl < sr else 0
            if expr.op == "LE":
                return 1 if sl <= sr else 0
            if expr.op == "GT":
                return 1 if sl > sr else 0
            if expr.op == "GE":
                return 1 if sl >= sr else 0
            raise LisanRuntimeError(94, f"Unknown binary op {expr.op}")
        if isinstance(expr, CallExpr):
            fn = self.info.functions[expr.name]
            vals = [self._eval_expr(a) for a in expr.args]
            return self._eval_call(fn, vals)
        if isinstance(expr, IndexGet):
            base = int(self._eval_expr(expr.base))
            idx = self._signed_int(int(self._eval_expr(expr.index)))
            if isinstance(expr.base, VarRef):
                arr_sz = self._lookup_array_size(expr.base.name)
                if arr_sz > 0 and not (0 <= idx < arr_sz):
                    raise _ThrowSignal(ERR_BOUNDS)
            return self._mem_read(base + idx)
        if isinstance(expr, MatGet):
            base = int(self._eval_expr(expr.matrix))
            row = self._signed_int(int(self._eval_expr(expr.row)))
            col = self._signed_int(int(self._eval_expr(expr.col)))
            rows = self._signed_int(self._mem_read(base - 2))
            cols = self._signed_int(self._mem_read(base - 1))
            if not (0 <= row < rows and 0 <= col < cols):
                raise _ThrowSignal(ERR_BOUNDS)
            return self._mem_read(base + row * cols + col)
        if isinstance(expr, FieldGet):
            base = int(self._eval_expr(expr.base))
            layout = self.info.structs[expr.struct_name]
            off = layout.field_offsets[expr.field_name]
            if layout.field_types[expr.field_name].is_hybit():
                return _HybitVal(tuple(self._mem_read(base + off + i) & 0xFF for i in range(18)))
            return self._mem_read(base + off)
        if isinstance(expr, AddrOf):
            return self._addr_of(expr.name)
        if isinstance(expr, LoadExpr):
            addr = int(self._eval_expr(expr.addr))
            return self._mem_read(addr)
        if isinstance(expr, PopExpr):
            if not self._stack:
                raise _ThrowSignal(ERR_STACK_UNDERFLOW)
            return self._stack.pop()
        if isinstance(expr, AllocExpr):
            words = self._signed_int(int(self._eval_expr(expr.words)))
            return self._heap_alloc(words)
        if isinstance(expr, StructNew):
            layout = self.info.structs[expr.struct_name]
            return self._heap_alloc(layout.size)
        if isinstance(expr, UartExpr):
            if expr.op == "RX_STATUS":
                return 1 if self.rx_queue else 0
            if expr.op == "GETC_POLL":
                return self.rx_queue.pop(0) if self.rx_queue else 0
            if expr.op == "GETC_TRY":
                return self.rx_queue.pop(0) if self.rx_queue else self._norm_int(-1)
            if expr.op == "READ_INPUT":
                return self.rx_queue.pop(0) if self.rx_queue else 0
            raise LisanRuntimeError(93, f"Unknown UART op {expr.op}")
        if isinstance(expr, CodexOp):
            return self._eval_codex(expr)
        raise LisanRuntimeError(92, f"Unsupported expression {type(expr)!r}")

    def _eval_codex(self, expr: CodexOp) -> Any:
        op = expr.op
        if op == "CZERO":
            return _HybitVal((0,) * 18, ovf=False)
        if op == "HLOAD_IDX":
            idx = self._signed_int(int(self._eval_expr(expr.args[0])))
            if not (1 <= idx <= 28):
                raise _ThrowSignal(ERR_CODEX_RANGE)
            ch = master_index_to_letter(idx)
            return _HybitVal(canonical_vector(ch), ovf=False)
        if op == "HCADD":
            a = self._eval_expr(expr.args[0])
            b = self._eval_expr(expr.args[1])
            assert isinstance(a, _HybitVal) and isinstance(b, _HybitVal)
            sums = [a.vec[i] + b.vec[i] for i in range(18)]
            if self.hw:
                ovf = a.ovf or b.ovf or any(x > 0xFF for x in sums)
                return _HybitVal(tuple(x & 0xFF for x in sums), ovf=ovf)
            return _HybitVal(tuple(sums), ovf=False)
        if op == "CGET":
            h = self._eval_expr(expr.args[0])
            idx = self._signed_int(int(self._eval_expr(expr.args[1])))
            assert isinstance(h, _HybitVal)
            if not (0 <= idx <= 17):
                return 0
            return self._norm_int(h.vec[idx])
        if op == "CSET":
            h = self._eval_expr(expr.args[0])
            idx = self._signed_int(int(self._eval_expr(expr.args[1])))
            val = int(self._eval_expr(expr.args[2]))
            assert isinstance(h, _HybitVal)
            if not (0 <= idx <= 17):
                raise _ThrowSignal(ERR_COMP_RANGE)
            out = list(h.vec)
            out[idx] = (val & 0xFF) if self.hw else val
            return _HybitVal(tuple(out), ovf=h.ovf)
        if op == "CEQ":
            a = self._eval_expr(expr.args[0])
            b = self._eval_expr(expr.args[1])
            assert isinstance(a, _HybitVal) and isinstance(b, _HybitVal)
            return 1 if a.vec == b.vec else 0
        if op == "HGRD":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            hstar_ok = (h.vec[17] == h.vec[7]) and (2 * h.vec[17] <= h.vec[0])
            return 1 if (guard_check(h.vec) and not h.ovf and hstar_ok) else 0
        if op == "HGRD_ASSERT":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            hstar_ok = (h.vec[17] == h.vec[7]) and (2 * h.vec[17] <= h.vec[0])
            if not (guard_check(h.vec) and not h.ovf and hstar_ok):
                raise _ThrowSignal(ERR_GUARD)
            return 0
        if op == "CTHETA":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(h.vec[0])
        if op == "CU":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(compute_U(h.vec))
        if op == "CRHO":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(h.vec[0] - compute_U(h.vec))
        if op == "CMOD4":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(h.vec[0] & 3)
        if op == "HNRM2":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(norm2(h.vec))
        if op == "HDIST":
            a = self._eval_expr(expr.args[0])
            b = self._eval_expr(expr.args[1])
            assert isinstance(a, _HybitVal) and isinstance(b, _HybitVal)
            d2 = sum((a.vec[i] - b.vec[i]) ** 2 for i in range(14))
            return self._norm_int(d2)
        if op == "HDOT":
            a = self._eval_expr(expr.args[0])
            b = self._eval_expr(expr.args[1])
            assert isinstance(a, _HybitVal) and isinstance(b, _HybitVal)
            dot = sum(a.vec[i] * b.vec[i] for i in range(14))
            return self._norm_int(dot)
        if op == "HPACK":
            h = self._eval_expr(expr.args[0])
            widx = self._signed_int(int(self._eval_expr(expr.args[1])))
            assert isinstance(h, _HybitVal)
            packed = _nibble_pack(list(h.vec))
            words = [
                int.from_bytes(bytes(packed[0:4]), "little"),
                int.from_bytes(bytes(packed[4:8]), "little"),
                (_compute_guard_status(list(h.vec)) << 8) | packed[8],
            ]
            return self._norm_int(words[widx] if 0 <= widx <= 2 else 0)
        if op == "HCRC":
            h = self._eval_expr(expr.args[0])
            assert isinstance(h, _HybitVal)
            return self._norm_int(serialize_letter(list(h.vec)).digest)
        raise LisanRuntimeError(91, f"Unknown codex op {op}")
