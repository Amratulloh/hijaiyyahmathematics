"""Typed AST node definitions for the 28-letter Hijaiyyah programming language."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union


@dataclass(frozen=True, slots=True)
class TypeSpec:
    """Static type specifier."""

    kind: str  # void | int | bool | str | hybit | ptr | struct
    struct_name: Optional[str] = None

    def is_hybit(self) -> bool:
        return self.kind == "hybit"

    def is_void(self) -> bool:
        return self.kind == "void"

    def __str__(self) -> str:
        if self.kind == "struct" and self.struct_name:
            return f"struct<{self.struct_name}>"
        return self.kind


VOID_TYPE = TypeSpec("void")
INT_TYPE = TypeSpec("int")
BOOL_TYPE = TypeSpec("bool")
STR_TYPE = TypeSpec("str")
HYBIT_TYPE = TypeSpec("hybit")
PTR_TYPE = TypeSpec("ptr")


# ── Expressions ─────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Expr:
    """Base AST expression node."""


@dataclass(frozen=True)
class IntLit(Expr):
    value: int


@dataclass(frozen=True)
class BoolLit(Expr):
    value: bool


@dataclass(frozen=True)
class StrLit(Expr):
    value: str


@dataclass(frozen=True)
class HybitLetterLit(Expr):
    letter: str  # single pure letter in ا..ي


@dataclass(frozen=True)
class HybitWordLit(Expr):
    letters: str  # 1..28 pure letters in ا..ي


@dataclass(frozen=True)
class VarRef(Expr):
    name: str


@dataclass(frozen=True)
class UnaryOp(Expr):
    op: str  # NEG | BIT_NOT | LOG_NOT
    operand: Expr


@dataclass(frozen=True)
class BinaryOp(Expr):
    op: str  # ADD|SUB|MUL|DIV|MOD|BIT_AND|BIT_OR|BIT_XOR|SHL|SHR|EQ|NE|LT|LE|GT|GE|LOG_AND|LOG_OR
    left: Expr
    right: Expr


@dataclass(frozen=True)
class CallExpr(Expr):
    name: str
    args: Tuple[Expr, ...]


@dataclass(frozen=True)
class IndexGet(Expr):
    base: Expr
    index: Expr


@dataclass(frozen=True)
class MatGet(Expr):
    matrix: Expr
    row: Expr
    col: Expr


@dataclass(frozen=True)
class FieldGet(Expr):
    base: Expr
    struct_name: str
    field_name: str


@dataclass(frozen=True)
class AddrOf(Expr):
    name: str


@dataclass(frozen=True)
class LoadExpr(Expr):
    addr: Expr


@dataclass(frozen=True)
class PopExpr(Expr):
    pass


@dataclass(frozen=True)
class AllocExpr(Expr):
    words: Expr


@dataclass(frozen=True)
class StructNew(Expr):
    struct_name: str


@dataclass(frozen=True)
class UartExpr(Expr):
    op: str  # RX_STATUS | GETC_POLL | GETC_TRY | READ_INPUT


@dataclass(frozen=True)
class CodexOp(Expr):
    """Canonical 18D Hybit / Codex / geometric operation."""

    op: str  # HLOAD_IDX|HCADD|CGET|CSET|CZERO|CEQ|HGRD|HGRD_ASSERT|CTHETA|CU|CRHO|CMOD4|HNRM2|...
    args: Tuple[Expr, ...]


# ── Statements ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Stmt:
    """Base AST statement node."""


@dataclass(frozen=True)
class ConstDecl(Stmt):
    typ: TypeSpec
    name: str
    init: Expr


@dataclass(frozen=True)
class VarDecl(Stmt):
    typ: TypeSpec
    name: str
    init: Expr


@dataclass(frozen=True)
class ArrayDecl(Stmt):
    elem_type: TypeSpec
    name: str
    size: int


@dataclass(frozen=True)
class MatrixDecl(Stmt):
    elem_type: TypeSpec
    name: str
    rows: int
    cols: int


@dataclass(frozen=True)
class AssignStmt(Stmt):
    name: str
    value: Expr


@dataclass(frozen=True)
class IndexAssignStmt(Stmt):
    base: Expr
    index: Expr
    value: Expr


@dataclass(frozen=True)
class MatAssignStmt(Stmt):
    matrix: Expr
    row: Expr
    col: Expr
    value: Expr


@dataclass(frozen=True)
class FieldAssignStmt(Stmt):
    base_name: str
    struct_name: str
    field_name: str
    value: Expr


@dataclass(frozen=True)
class IfStmt(Stmt):
    cond: Expr
    then_body: Tuple[Stmt, ...]
    else_body: Tuple[Stmt, ...]


@dataclass(frozen=True)
class WhileStmt(Stmt):
    cond: Expr
    body: Tuple[Stmt, ...]


@dataclass(frozen=True)
class ForStmt(Stmt):
    init: Stmt
    cond: Expr
    step: Stmt
    body: Tuple[Stmt, ...]


@dataclass(frozen=True)
class BreakStmt(Stmt):
    pass


@dataclass(frozen=True)
class ContinueStmt(Stmt):
    pass


@dataclass(frozen=True)
class ReturnStmt(Stmt):
    value: Optional[Expr]


@dataclass(frozen=True)
class ExprStmt(Stmt):
    expr: Expr


@dataclass(frozen=True)
class StoreStmt(Stmt):
    addr: Expr
    value: Expr


@dataclass(frozen=True)
class PushStmt(Stmt):
    value: Expr


@dataclass(frozen=True)
class FreeStmt(Stmt):
    ptr: Expr


@dataclass(frozen=True)
class PrintIntStmt(Stmt):
    value: Expr


@dataclass(frozen=True)
class PrintStrStmt(Stmt):
    value: Expr


@dataclass(frozen=True)
class UartPutcStmt(Stmt):
    byte: Expr


@dataclass(frozen=True)
class TryCatchStmt(Stmt):
    try_body: Tuple[Stmt, ...]
    err_name: str
    catch_body: Tuple[Stmt, ...]


@dataclass(frozen=True)
class ThrowStmt(Stmt):
    code: Expr


@dataclass(frozen=True)
class HaltStmt(Stmt):
    exit_code: Expr


# ── Top-Level Items ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ImportDecl:
    module_name: str


@dataclass(frozen=True)
class FieldSpec:
    typ: TypeSpec
    name: str


@dataclass(frozen=True)
class StructDef:
    name: str
    fields: Tuple[FieldSpec, ...]


@dataclass(frozen=True)
class ParamSpec:
    typ: TypeSpec
    name: str


@dataclass(frozen=True)
class FnDef:
    ret_type: TypeSpec
    name: str
    params: Tuple[ParamSpec, ...]
    body: Tuple[Stmt, ...]


TopDecl = Union[ImportDecl, StructDef, FnDef, ConstDecl, VarDecl, ArrayDecl, MatrixDecl]


@dataclass
class ProgramAST:
    """Parsed 28-letter Hijaiyyah program unit (module or executable)."""

    imports: List[ImportDecl] = field(default_factory=list)
    structs: List[StructDef] = field(default_factory=list)
    globals: List[Union[ConstDecl, VarDecl, ArrayDecl, MatrixDecl]] = field(default_factory=list)
    functions: List[FnDef] = field(default_factory=list)
    body: List[Stmt] = field(default_factory=list)
