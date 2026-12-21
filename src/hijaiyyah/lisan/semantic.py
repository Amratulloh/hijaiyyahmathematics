"""Stage 4: Module resolution, semantic validation, type checking & guard analysis.

Responsibilities:
- Resolves ``IMPORT`` declarations from local directories and
  ``bahasa-hijaiyyah/stdlib/`` (with cycle detection and duplicate-import skipping).
- Validates unique declarations for structs, functions, globals, and parameters.
- Computes deterministic Data RAM field offsets for every ``StructDef``.
- Checks lexical scoping, ``const`` immutability, arity, type compatibility,
  ``BREAK``/``CONTINUE`` loop enclosure, and ``RETURN`` placement.
- Performs static canonical codex checks (valid 1..28 letter indices, 0..17
  component indices, and six-guard + ``H*`` properties via ``hijaiyyah.core.guards``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.core.guards import guard_check
from hijaiyyah.lisan.alphabet import canonical_vector, canonical_word_vector
from hijaiyyah.lisan.ast_nodes import (
    BOOL_TYPE,
    HYBIT_TYPE,
    INT_TYPE,
    PTR_TYPE,
    STR_TYPE,
    VOID_TYPE,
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
    ProgramAST,
    PushStmt,
    ReturnStmt,
    Stmt,
    StoreStmt,
    StrLit,
    StructDef,
    StructNew,
    ThrowStmt,
    TryCatchStmt,
    TypeSpec,
    UartExpr,
    UartPutcStmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhileStmt,
)
from hijaiyyah.lisan.parser import parse_program

ROOT_DIR = Path(__file__).resolve().parents[3]
STDLIB_DIR = ROOT_DIR / "bahasa-hijaiyyah" / "stdlib"

#: Built-in mapping from pure Hijaiyyah stdlib module names to filenames.
STDLIB_MODULE_MAP: Dict[str, str] = {
    "حسبب": "math.hij",     # hisab-math (pure non-Alif letters)
    "صفف": "array.hij",     # saff-array
    "مصف": "matrix.hij",    # masf-matrix
    "ذكر": "memory.hij",    # dzikr-memory (pure 28 letters, no ta marbutah)
    "دخل": "io.hij",        # dakhl-io
    "قدس": "codex.hij",     # quds-codex
}


class LisanSemanticError(HijaiyyahError):
    """Raised when a parsed program violates scope, type, module, or control rules."""


@dataclass
class SymbolInfo:
    name: str
    typ: TypeSpec
    is_const: bool = False
    kind: str = "var"  # var | const | param | array | matrix
    array_size: int = 0
    rows: int = 0
    cols: int = 0


@dataclass
class StructLayout:
    name: str
    size: int
    field_offsets: Dict[str, int]
    field_types: Dict[str, TypeSpec]


@dataclass
class SemanticInfo:
    """Validated, module-linked semantic snapshot ready for evaluation/compilation."""

    linked_program: ProgramAST
    structs: Dict[str, StructLayout] = field(default_factory=dict)
    functions: Dict[str, FnDef] = field(default_factory=dict)
    globals: Dict[str, SymbolInfo] = field(default_factory=dict)
    loaded_modules: List[str] = field(default_factory=list)
    static_guard_pass_count: int = 0
    static_guard_fail_count: int = 0
    uses_hybit_literal_hstar: bool = False


def _resolve_module_path(
    module_name: str,
    search_dirs: Sequence[Path],
) -> Optional[Path]:
    # 1. Exact <module_name>.hij in caller search directories
    for d in search_dirs:
        cand = d / f"{module_name}.hij"
        if cand.is_file():
            return cand
    # 2. Canonical stdlib map
    mapped = STDLIB_MODULE_MAP.get(module_name)
    if mapped is not None:
        for d in (*search_dirs, STDLIB_DIR):
            cand = d / mapped
            if cand.is_file():
                return cand
    # 3. Direct stdlib lookup
    cand_std = STDLIB_DIR / f"{module_name}.hij"
    if cand_std.is_file():
        return cand_std
    return None


def link_modules(
    program: ProgramAST,
    search_dirs: Sequence[Path] = (),
    _visited: Optional[Set[str]] = None,
    _stack: Optional[List[str]] = None,
) -> Tuple[ProgramAST, List[str]]:
    """Recursively load and link imported pure-Hijaiyyah modules."""
    visited = set() if _visited is None else _visited
    stack = [] if _stack is None else _stack
    loaded: list[str] = []

    merged = ProgramAST()
    for imp in program.imports:
        mname = imp.module_name
        if mname in stack:
            raise LisanSemanticError(
                f"Circular module import detected: {' -> '.join(stack)} -> {mname}"
            )
        if mname in visited:
            continue
        mpath = _resolve_module_path(mname, search_dirs)
        if mpath is None:
            raise LisanSemanticError(f"Cannot resolve imported Hijaiyyah module '{mname}'")
        mod_src = mpath.read_text(encoding="utf-8")
        mod_ast = parse_program(mod_src)
        stack.append(mname)
        linked_mod, sub_loaded = link_modules(
            mod_ast,
            [mpath.parent, *search_dirs],
            visited,
            stack,
        )
        stack.pop()
        visited.add(mname)
        loaded.extend(sub_loaded)
        loaded.append(mname)

        merged.structs.extend(linked_mod.structs)
        merged.globals.extend(linked_mod.globals)
        merged.functions.extend(linked_mod.functions)
        merged.body.extend(linked_mod.body)

    merged.structs.extend(program.structs)
    merged.globals.extend(program.globals)
    merged.functions.extend(program.functions)
    merged.body.extend(program.body)
    return merged, loaded


def _scalar_compatible(dst: TypeSpec, src: TypeSpec) -> bool:
    if dst == src:
        return True
    if dst.is_hybit() or src.is_hybit():
        return dst.is_hybit() and src.is_hybit()
    if dst.is_void() or src.is_void():
        return False
    # int, bool, ptr, str, struct-pointer are all 32-bit word values on HCPU
    return True


class _SemanticChecker:
    def __init__(self, program: ProgramAST, loaded_modules: List[str]) -> None:
        self.info = SemanticInfo(linked_program=program, loaded_modules=loaded_modules)
        self._scopes: list[dict[str, SymbolInfo]] = [self.info.globals]
        self._loop_depth = 0
        self._current_fn: Optional[FnDef] = None

    def _define(self, sym: SymbolInfo) -> None:
        cur = self._scopes[-1]
        if sym.name in cur:
            raise LisanSemanticError(f"Duplicate symbol '{sym.name}' in the same scope")
        cur[sym.name] = sym

    def _lookup(self, name: str) -> SymbolInfo:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        raise LisanSemanticError(f"Undefined symbol '{name}'")

    def _push_scope(self) -> None:
        self._scopes.append({})

    def _pop_scope(self) -> None:
        self._scopes.pop()

    def _check_type_exists(self, typ: TypeSpec) -> None:
        if typ.kind == "struct":
            assert typ.struct_name is not None
            if typ.struct_name not in self.info.structs:
                raise LisanSemanticError(f"Unknown struct type '{typ.struct_name}'")

    def _compute_struct_layouts(self, structs: Sequence[StructDef]) -> None:
        for st in structs:
            if st.name in self.info.structs:
                raise LisanSemanticError(f"Duplicate struct definition '{st.name}'")
            offsets: dict[str, int] = {}
            ftypes: dict[str, TypeSpec] = {}
            cur = 0
            for f in st.fields:
                if f.name in offsets:
                    raise LisanSemanticError(f"Duplicate field '{f.name}' in struct '{st.name}'")
                offsets[f.name] = cur
                ftypes[f.name] = f.typ
                cur += 18 if f.typ.is_hybit() else 1
            self.info.structs[st.name] = StructLayout(st.name, max(cur, 1), offsets, ftypes)

    def run(self) -> SemanticInfo:
        prog = self.info.linked_program
        self._compute_struct_layouts(prog.structs)

        # Pass 1: register function signatures so mutual/forward recursion works
        for fn in prog.functions:
            if fn.name in self.info.functions:
                raise LisanSemanticError(f"Duplicate function definition '{fn.name}'")
            self._check_type_exists(fn.ret_type)
            seen_p: set[str] = set()
            for p in fn.params:
                self._check_type_exists(p.typ)
                if p.name in seen_p:
                    raise LisanSemanticError(f"Duplicate parameter '{p.name}' in fn '{fn.name}'")
                seen_p.add(p.name)
            self.info.functions[fn.name] = fn

        # Pass 2: globals
        for g in prog.globals:
            self._check_stmt(g)

        # Pass 3: function bodies
        for fn in prog.functions:
            self._current_fn = fn
            self._push_scope()
            for p in fn.params:
                self._define(SymbolInfo(p.name, p.typ, is_const=False, kind="param"))
            for s in fn.body:
                self._check_stmt(s)
            self._pop_scope()
            self._current_fn = None

        # Pass 4: top-level executable statements
        for s in prog.body:
            self._check_stmt(s)

        return self.info

    def _check_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, ConstDecl):
            self._check_type_exists(stmt.typ)
            if stmt.typ.is_void():
                raise LisanSemanticError(f"Constant '{stmt.name}' cannot have void type")
            it = self._check_expr(stmt.init)
            if not _scalar_compatible(stmt.typ, it):
                raise LisanSemanticError(
                    f"Type mismatch in const '{stmt.name}': expected {stmt.typ}, got {it}"
                )
            self._define(SymbolInfo(stmt.name, stmt.typ, is_const=True, kind="const"))
            return

        if isinstance(stmt, VarDecl):
            self._check_type_exists(stmt.typ)
            if stmt.typ.is_void():
                raise LisanSemanticError(f"Variable '{stmt.name}' cannot have void type")
            it = self._check_expr(stmt.init)
            if not _scalar_compatible(stmt.typ, it):
                raise LisanSemanticError(
                    f"Type mismatch in var '{stmt.name}': expected {stmt.typ}, got {it}"
                )
            self._define(SymbolInfo(stmt.name, stmt.typ, is_const=False, kind="var"))
            return

        if isinstance(stmt, ArrayDecl):
            self._check_type_exists(stmt.elem_type)
            if stmt.size <= 0:
                raise LisanSemanticError(f"Array '{stmt.name}' size must be > 0")
            if stmt.elem_type.is_hybit():
                raise LisanSemanticError("Arrays of hybit are not yet direct word-indexed")
            self._define(
                SymbolInfo(stmt.name, PTR_TYPE, is_const=True, kind="array", array_size=stmt.size)
            )
            return

        if isinstance(stmt, MatrixDecl):
            self._check_type_exists(stmt.elem_type)
            if stmt.rows <= 0 or stmt.cols <= 0:
                raise LisanSemanticError(f"Matrix '{stmt.name}' dimensions must be > 0")
            self._define(
                SymbolInfo(
                    stmt.name, PTR_TYPE, is_const=True, kind="matrix",
                    array_size=stmt.rows * stmt.cols, rows=stmt.rows, cols=stmt.cols,
                )
            )
            return

        if isinstance(stmt, AssignStmt):
            sym = self._lookup(stmt.name)
            if sym.is_const:
                raise LisanSemanticError(f"Cannot assign to immutable constant/array '{stmt.name}'")
            vt = self._check_expr(stmt.value)
            if not _scalar_compatible(sym.typ, vt):
                raise LisanSemanticError(
                    f"Type mismatch assigning to '{stmt.name}': expected {sym.typ}, got {vt}"
                )
            return

        if isinstance(stmt, IndexAssignStmt):
            self._check_expr(stmt.base)
            it = self._check_expr(stmt.index)
            if it.is_hybit():
                raise LisanSemanticError("Array index cannot be a Hybit")
            vt = self._check_expr(stmt.value)
            if vt.is_hybit():
                raise LisanSemanticError("Index assignment value must be a 32-bit scalar")
            return

        if isinstance(stmt, MatAssignStmt):
            self._check_expr(stmt.matrix)
            self._check_expr(stmt.row)
            self._check_expr(stmt.col)
            self._check_expr(stmt.value)
            return

        if isinstance(stmt, FieldAssignStmt):
            self._lookup(stmt.base_name)
            if stmt.struct_name not in self.info.structs:
                raise LisanSemanticError(f"Unknown struct '{stmt.struct_name}'")
            layout = self.info.structs[stmt.struct_name]
            if stmt.field_name not in layout.field_offsets:
                raise LisanSemanticError(
                    f"Unknown field '{stmt.field_name}' on struct '{stmt.struct_name}'"
                )
            ft = layout.field_types[stmt.field_name]
            vt = self._check_expr(stmt.value)
            if not _scalar_compatible(ft, vt):
                raise LisanSemanticError(
                    f"Field '{stmt.struct_name}.{stmt.field_name}' expects {ft}, got {vt}"
                )
            return

        if isinstance(stmt, IfStmt):
            ct = self._check_expr(stmt.cond)
            if ct.is_hybit():
                raise LisanSemanticError("IF condition cannot be a Hybit")
            self._push_scope()
            for s in stmt.then_body:
                self._check_stmt(s)
            self._pop_scope()
            self._push_scope()
            for s in stmt.else_body:
                self._check_stmt(s)
            self._pop_scope()
            return

        if isinstance(stmt, WhileStmt):
            ct = self._check_expr(stmt.cond)
            if ct.is_hybit():
                raise LisanSemanticError("WHILE condition cannot be a Hybit")
            self._loop_depth += 1
            self._push_scope()
            for s in stmt.body:
                self._check_stmt(s)
            self._pop_scope()
            self._loop_depth -= 1
            return

        if isinstance(stmt, ForStmt):
            self._push_scope()
            self._check_stmt(stmt.init)
            ct = self._check_expr(stmt.cond)
            if ct.is_hybit():
                raise LisanSemanticError("FOR condition cannot be a Hybit")
            self._check_stmt(stmt.step)
            self._loop_depth += 1
            for s in stmt.body:
                self._check_stmt(s)
            self._loop_depth -= 1
            self._pop_scope()
            return

        if isinstance(stmt, (BreakStmt, ContinueStmt)):
            if self._loop_depth <= 0:
                kind = "BREAK" if isinstance(stmt, BreakStmt) else "CONTINUE"
                raise LisanSemanticError(f"{kind} used outside any loop")
            return

        if isinstance(stmt, ReturnStmt):
            if self._current_fn is None:
                raise LisanSemanticError("RETURN used outside any function")
            if stmt.value is None:
                if not self._current_fn.ret_type.is_void():
                    raise LisanSemanticError(
                        f"Function '{self._current_fn.name}' must return "
                        f"{self._current_fn.ret_type}"
                    )
            else:
                vt = self._check_expr(stmt.value)
                if not _scalar_compatible(self._current_fn.ret_type, vt):
                    raise LisanSemanticError(
                        f"Function '{self._current_fn.name}' returns {self._current_fn.ret_type}, "
                        f"got {vt}"
                    )
            return

        if isinstance(stmt, ExprStmt):
            self._check_expr(stmt.expr)
            return

        if isinstance(stmt, StoreStmt):
            self._check_expr(stmt.addr)
            self._check_expr(stmt.value)
            return

        if isinstance(stmt, PushStmt):
            vt = self._check_expr(stmt.value)
            if vt.is_hybit():
                raise LisanSemanticError("PUSH takes a 32-bit scalar value")
            return

        if isinstance(stmt, FreeStmt):
            self._check_expr(stmt.ptr)
            return

        if isinstance(stmt, PrintIntStmt):
            vt = self._check_expr(stmt.value)
            if vt.is_hybit():
                raise LisanSemanticError("PRINT_INT takes a scalar; project component first")
            return

        if isinstance(stmt, PrintStrStmt):
            self._check_expr(stmt.value)
            return

        if isinstance(stmt, UartPutcStmt):
            self._check_expr(stmt.byte)
            return

        if isinstance(stmt, TryCatchStmt):
            self._push_scope()
            for s in stmt.try_body:
                self._check_stmt(s)
            self._pop_scope()
            self._push_scope()
            self._define(SymbolInfo(stmt.err_name, INT_TYPE, is_const=True, kind="var"))
            for s in stmt.catch_body:
                self._check_stmt(s)
            self._pop_scope()
            return

        if isinstance(stmt, ThrowStmt):
            self._check_expr(stmt.code)
            return

        if isinstance(stmt, HaltStmt):
            self._check_expr(stmt.exit_code)
            return

        raise LisanSemanticError(f"Unknown statement node: {type(stmt)!r}")

    def _check_expr(self, expr: Expr) -> TypeSpec:
        if isinstance(expr, IntLit):
            return INT_TYPE
        if isinstance(expr, BoolLit):
            return BOOL_TYPE
        if isinstance(expr, StrLit):
            return STR_TYPE
        if isinstance(expr, HybitLetterLit):
            vec = canonical_vector(expr.letter)
            if guard_check(vec):
                self.info.static_guard_pass_count += 1
            else:
                self.info.static_guard_fail_count += 1
            if vec[17] != 0:
                self.info.uses_hybit_literal_hstar = True
            return HYBIT_TYPE
        if isinstance(expr, HybitWordLit):
            vec = canonical_word_vector(expr.letters)
            if guard_check(vec):
                self.info.static_guard_pass_count += 1
            else:
                self.info.static_guard_fail_count += 1
            if vec[17] != 0:
                self.info.uses_hybit_literal_hstar = True
            return HYBIT_TYPE
        if isinstance(expr, VarRef):
            return self._lookup(expr.name).typ
        if isinstance(expr, UnaryOp):
            ot = self._check_expr(expr.operand)
            if ot.is_hybit():
                raise LisanSemanticError(f"Unary op {expr.op} cannot apply to Hybit")
            return BOOL_TYPE if expr.op == "LOG_NOT" else INT_TYPE
        if isinstance(expr, BinaryOp):
            lt = self._check_expr(expr.left)
            rt = self._check_expr(expr.right)
            if lt.is_hybit() or rt.is_hybit():
                raise LisanSemanticError(
                    f"Scalar binary op {expr.op} cannot apply to Hybit (use HCADD/CEQ/HDOT)"
                )
            if expr.op in ("EQ", "NE", "LT", "LE", "GT", "GE", "LOG_AND", "LOG_OR"):
                return BOOL_TYPE
            return INT_TYPE
        if isinstance(expr, CallExpr):
            if expr.name not in self.info.functions:
                raise LisanSemanticError(f"Undefined function '{expr.name}'")
            fn = self.info.functions[expr.name]
            if len(expr.args) != len(fn.params):
                raise LisanSemanticError(
                    f"Function '{expr.name}' expects {len(fn.params)} args, got {len(expr.args)}"
                )
            for arg, param in zip(expr.args, fn.params, strict=True):
                at = self._check_expr(arg)
                if not _scalar_compatible(param.typ, at):
                    raise LisanSemanticError(
                        f"Argument '{param.name}' of '{expr.name}' expects {param.typ}, got {at}"
                    )
            return fn.ret_type
        if isinstance(expr, IndexGet):
            self._check_expr(expr.base)
            self._check_expr(expr.index)
            return INT_TYPE
        if isinstance(expr, MatGet):
            self._check_expr(expr.matrix)
            self._check_expr(expr.row)
            self._check_expr(expr.col)
            return INT_TYPE
        if isinstance(expr, FieldGet):
            self._check_expr(expr.base)
            if expr.struct_name not in self.info.structs:
                raise LisanSemanticError(f"Unknown struct '{expr.struct_name}'")
            layout = self.info.structs[expr.struct_name]
            if expr.field_name not in layout.field_offsets:
                raise LisanSemanticError(
                    f"Unknown field '{expr.field_name}' on struct '{expr.struct_name}'"
                )
            return layout.field_types[expr.field_name]
        if isinstance(expr, AddrOf):
            self._lookup(expr.name)
            return PTR_TYPE
        if isinstance(expr, LoadExpr):
            self._check_expr(expr.addr)
            return INT_TYPE
        if isinstance(expr, PopExpr):
            return INT_TYPE
        if isinstance(expr, AllocExpr):
            self._check_expr(expr.words)
            return PTR_TYPE
        if isinstance(expr, StructNew):
            if expr.struct_name not in self.info.structs:
                raise LisanSemanticError(f"Unknown struct '{expr.struct_name}'")
            return TypeSpec("struct", expr.struct_name)
        if isinstance(expr, UartExpr):
            return INT_TYPE
        if isinstance(expr, CodexOp):
            for a in expr.args:
                self._check_expr(a)
            if expr.op in ("HLOAD_IDX", "HCADD", "CSET", "CZERO"):
                return HYBIT_TYPE
            if expr.op in ("CEQ", "HGRD"):
                return BOOL_TYPE
            if expr.op == "HGRD_ASSERT":
                return VOID_TYPE
            return INT_TYPE
        raise LisanSemanticError(f"Unknown expression node: {type(expr)!r}")


def analyze_program(
    program: ProgramAST,
    *,
    search_dirs: Sequence[Path] = (),
) -> SemanticInfo:
    """Link imports and semantically validate a parsed Hijaiyyah program."""
    linked, loaded = link_modules(program, search_dirs=search_dirs)
    return _SemanticChecker(linked, loaded).run()
