"""Stage 2 & 3: Deterministic LL(1) parser, pure-28 formatter, and AST builder.

Because every operator and statement uses a fixed-arity Polish prefix form with
explicit ``صب`` / ``صت`` block delimiters and self-delimiting tokens from
:mod:`hijaiyyah.lisan.lexer`, the grammar is strictly **LL(1)** with zero
backtracking, zero precedence ambiguity, zero dangling-else ambiguity, and zero
dependence on parentheses or whitespace.
"""

from __future__ import annotations

from typing import Final, Optional, Sequence, Tuple

from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.lisan.alphabet import (
    KIND_TO_TAG,
    LisanCodecError,
    encode_hybit_letter,
    encode_hybit_word,
    encode_ident,
    encode_numeral,
    encode_string,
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
    FieldSpec,
    FnDef,
    ForStmt,
    FreeStmt,
    HaltStmt,
    HybitLetterLit,
    HybitWordLit,
    IfStmt,
    ImportDecl,
    IndexAssignStmt,
    IndexGet,
    IntLit,
    LoadExpr,
    MatAssignStmt,
    MatGet,
    MatrixDecl,
    ParamSpec,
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
from hijaiyyah.lisan.lexer import HijToken, TokenKind, tokenize


class LisanParseError(HijaiyyahError):
    """Raised on any grammar violation during deterministic LL(1) parsing."""

    def __init__(self, message: str, token: Optional[HijToken] = None) -> None:
        self.token = token
        if token is not None:
            super().__init__(f"[line {token.line}, col {token.col}] {message}")
        else:
            super().__init__(message)


_UNARY_KINDS: Final[dict[TokenKind, str]] = {
    TokenKind.NEG: "NEG",
    TokenKind.BIT_NOT: "BIT_NOT",
    TokenKind.LOG_NOT: "LOG_NOT",
}

_BINARY_KINDS: Final[dict[TokenKind, str]] = {
    TokenKind.ADD: "ADD",
    TokenKind.SUB: "SUB",
    TokenKind.MUL: "MUL",
    TokenKind.DIV: "DIV",
    TokenKind.MOD: "MOD",
    TokenKind.BIT_AND: "BIT_AND",
    TokenKind.BIT_OR: "BIT_OR",
    TokenKind.BIT_XOR: "BIT_XOR",
    TokenKind.SHL: "SHL",
    TokenKind.SHR: "SHR",
    TokenKind.EQ: "EQ",
    TokenKind.NE: "NE",
    TokenKind.LT: "LT",
    TokenKind.LE: "LE",
    TokenKind.GT: "GT",
    TokenKind.GE: "GE",
    TokenKind.LOG_AND: "LOG_AND",
    TokenKind.LOG_OR: "LOG_OR",
}

_UART_KINDS: Final[dict[TokenKind, str]] = {
    TokenKind.UART_RX_STATUS: "RX_STATUS",
    TokenKind.UART_GETC_POLL: "GETC_POLL",
    TokenKind.UART_GETC_TRY: "GETC_TRY",
    TokenKind.READ_INPUT: "READ_INPUT",
}

_CODEX_ARITY: Final[dict[TokenKind, Tuple[str, int]]] = {
    TokenKind.HLOAD_IDX: ("HLOAD_IDX", 1),
    TokenKind.HCADD: ("HCADD", 2),
    TokenKind.CGET: ("CGET", 2),
    TokenKind.CSET: ("CSET", 3),
    TokenKind.CZERO: ("CZERO", 0),
    TokenKind.CEQ: ("CEQ", 2),
    TokenKind.HGRD: ("HGRD", 1),
    TokenKind.HGRD_ASSERT: ("HGRD_ASSERT", 1),
    TokenKind.CTHETA: ("CTHETA", 1),
    TokenKind.CU: ("CU", 1),
    TokenKind.CRHO: ("CRHO", 1),
    TokenKind.CMOD4: ("CMOD4", 1),
    TokenKind.HNRM2: ("HNRM2", 1),
    TokenKind.HDIST: ("HDIST", 2),
    TokenKind.HDOT: ("HDOT", 2),
    TokenKind.HPACK: ("HPACK", 2),
    TokenKind.HCRC: ("HCRC", 1),
}

_TYPE_MAP: Final[dict[TokenKind, str]] = {
    TokenKind.TYPE_VOID: "void",
    TokenKind.TYPE_INT: "int",
    TokenKind.TYPE_BOOL: "bool",
    TokenKind.TYPE_STR: "str",
    TokenKind.TYPE_HYBIT: "hybit",
    TokenKind.TYPE_PTR: "ptr",
}


class _Parser:
    """Strict single-token-lookahead LL(1) recursive-descent parser."""

    def __init__(self, tokens: Sequence[HijToken]) -> None:
        self._tokens = tokens
        self._pos = 0

    def peek(self) -> HijToken:
        return self._tokens[self._pos]

    def advance(self) -> HijToken:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def expect(self, kind: TokenKind) -> HijToken:
        tok = self.peek()
        if tok.kind is not kind:
            raise LisanParseError(f"Expected {kind.value}, got {tok.kind.value}", tok)
        return self.advance()

    def parse_program(self) -> ProgramAST:
        self.expect(TokenKind.PROG_BEGIN)
        prog = ProgramAST()
        while self.peek().kind not in (TokenKind.PROG_END, TokenKind.EOF):
            tok = self.peek()
            if tok.kind is TokenKind.IMPORT:
                self.advance()
                mod_tok = self.expect(TokenKind.IDENT)
                prog.imports.append(ImportDecl(str(mod_tok.value)))
            elif tok.kind is TokenKind.STRUCT_DEF:
                prog.structs.append(self.parse_struct_def())
            elif tok.kind is TokenKind.FN_DEF:
                prog.functions.append(self.parse_fn_def())
            elif tok.kind in (
                TokenKind.CONST_DECL,
                TokenKind.VAR_DECL,
                TokenKind.ARRAY_DECL,
                TokenKind.MATRIX_DECL,
            ):
                stmt = self.parse_stmt()
                assert isinstance(stmt, (ConstDecl, VarDecl, ArrayDecl, MatrixDecl))
                if prog.body:
                    # Global declarations after executable statements stay in body in order
                    prog.body.append(stmt)
                else:
                    prog.globals.append(stmt)
            else:
                prog.body.append(self.parse_stmt())
        self.expect(TokenKind.PROG_END)
        if self.peek().kind is not TokenKind.EOF:
            raise LisanParseError(
                f"Unexpected token {self.peek().kind.value} after PROG_END",
                self.peek(),
            )
        return prog

    def parse_type(self) -> TypeSpec:
        tok = self.advance()
        if tok.kind in _TYPE_MAP:
            return TypeSpec(_TYPE_MAP[tok.kind])
        if tok.kind is TokenKind.TYPE_STRUCT:
            name_tok = self.expect(TokenKind.IDENT)
            return TypeSpec("struct", str(name_tok.value))
        raise LisanParseError(f"Expected type specifier, got {tok.kind.value}", tok)

    def parse_struct_def(self) -> StructDef:
        self.expect(TokenKind.STRUCT_DEF)
        name = str(self.expect(TokenKind.IDENT).value)
        self.expect(TokenKind.BLOCK_BEGIN)
        fields: list[FieldSpec] = []
        while self.peek().kind is not TokenKind.BLOCK_END:
            if self.peek().kind is TokenKind.EOF:
                raise LisanParseError("Unterminated STRUCT_DEF block", self.peek())
            ftyp = self.parse_type()
            fname = str(self.expect(TokenKind.IDENT).value)
            fields.append(FieldSpec(ftyp, fname))
        self.expect(TokenKind.BLOCK_END)
        return StructDef(name, tuple(fields))

    def parse_fn_def(self) -> FnDef:
        self.expect(TokenKind.FN_DEF)
        ret_type = self.parse_type()
        name = str(self.expect(TokenKind.IDENT).value)
        self.expect(TokenKind.BLOCK_BEGIN)
        params: list[ParamSpec] = []
        while self.peek().kind is not TokenKind.BLOCK_END:
            if self.peek().kind is TokenKind.EOF:
                raise LisanParseError("Unterminated FN_DEF parameter list", self.peek())
            ptyp = self.parse_type()
            pname = str(self.expect(TokenKind.IDENT).value)
            params.append(ParamSpec(ptyp, pname))
        self.expect(TokenKind.BLOCK_END)
        body = self.parse_block()
        return FnDef(ret_type, name, tuple(params), body)

    def parse_block(self) -> Tuple[Stmt, ...]:
        self.expect(TokenKind.BLOCK_BEGIN)
        stmts: list[Stmt] = []
        while self.peek().kind is not TokenKind.BLOCK_END:
            if self.peek().kind is TokenKind.EOF:
                raise LisanParseError("Unterminated block (missing BLOCK_END)", self.peek())
            stmts.append(self.parse_stmt())
        self.expect(TokenKind.BLOCK_END)
        return tuple(stmts)

    def _parse_nonneg_numeral(self) -> int:
        tok = self.expect(TokenKind.NUM_POS)
        return int(tok.value)  # type: ignore[arg-type]

    def parse_stmt(self) -> Stmt:
        tok = self.peek()
        k = tok.kind

        if k is TokenKind.CONST_DECL:
            self.advance()
            typ = self.parse_type()
            name = str(self.expect(TokenKind.IDENT).value)
            init = self.parse_expr()
            return ConstDecl(typ, name, init)

        if k is TokenKind.VAR_DECL:
            self.advance()
            typ = self.parse_type()
            name = str(self.expect(TokenKind.IDENT).value)
            init = self.parse_expr()
            return VarDecl(typ, name, init)

        if k is TokenKind.ARRAY_DECL:
            self.advance()
            etyp = self.parse_type()
            name = str(self.expect(TokenKind.IDENT).value)
            size = self._parse_nonneg_numeral()
            return ArrayDecl(etyp, name, size)

        if k is TokenKind.MATRIX_DECL:
            self.advance()
            etyp = self.parse_type()
            name = str(self.expect(TokenKind.IDENT).value)
            rows = self._parse_nonneg_numeral()
            cols = self._parse_nonneg_numeral()
            return MatrixDecl(etyp, name, rows, cols)

        if k is TokenKind.ASSIGN:
            self.advance()
            name = str(self.expect(TokenKind.IDENT).value)
            val = self.parse_expr()
            return AssignStmt(name, val)

        if k is TokenKind.INDEX_ASSIGN:
            self.advance()
            base = self.parse_expr()
            idx = self.parse_expr()
            val = self.parse_expr()
            return IndexAssignStmt(base, idx, val)

        if k is TokenKind.MAT_ASSIGN:
            self.advance()
            mat = self.parse_expr()
            row = self.parse_expr()
            col = self.parse_expr()
            val = self.parse_expr()
            return MatAssignStmt(mat, row, col, val)

        if k is TokenKind.FIELD_ASSIGN:
            self.advance()
            bname = str(self.expect(TokenKind.IDENT).value)
            sname = str(self.expect(TokenKind.IDENT).value)
            fname = str(self.expect(TokenKind.IDENT).value)
            val = self.parse_expr()
            return FieldAssignStmt(bname, sname, fname, val)

        if k is TokenKind.IF:
            self.advance()
            cond = self.parse_expr()
            then_body = self.parse_block()
            else_body = self.parse_block()
            return IfStmt(cond, then_body, else_body)

        if k is TokenKind.WHILE:
            self.advance()
            cond = self.parse_expr()
            body = self.parse_block()
            return WhileStmt(cond, body)

        if k is TokenKind.FOR:
            self.advance()
            init_s = self.parse_stmt()
            cond = self.parse_expr()
            step_s = self.parse_stmt()
            body = self.parse_block()
            return ForStmt(init_s, cond, step_s, body)

        if k is TokenKind.BREAK:
            self.advance()
            return BreakStmt()

        if k is TokenKind.CONTINUE:
            self.advance()
            return ContinueStmt()

        if k is TokenKind.RETURN:
            self.advance()
            val = self.parse_expr()
            return ReturnStmt(val)

        if k is TokenKind.RETURN_VOID:
            self.advance()
            return ReturnStmt(None)

        if k is TokenKind.EXPR_STMT:
            self.advance()
            return ExprStmt(self.parse_expr())

        if k is TokenKind.STORE_STMT:
            self.advance()
            addr = self.parse_expr()
            val = self.parse_expr()
            return StoreStmt(addr, val)

        if k is TokenKind.PUSH_STMT:
            self.advance()
            return PushStmt(self.parse_expr())

        if k is TokenKind.FREE_STMT:
            self.advance()
            return FreeStmt(self.parse_expr())

        if k is TokenKind.PRINT_INT:
            self.advance()
            return PrintIntStmt(self.parse_expr())

        if k is TokenKind.PRINT_STR:
            self.advance()
            return PrintStrStmt(self.parse_expr())

        if k is TokenKind.UART_PUTC:
            self.advance()
            return UartPutcStmt(self.parse_expr())

        if k is TokenKind.TRY:
            self.advance()
            try_body = self.parse_block()
            err_name = str(self.expect(TokenKind.IDENT).value)
            catch_body = self.parse_block()
            return TryCatchStmt(try_body, err_name, catch_body)

        if k is TokenKind.THROW:
            self.advance()
            return ThrowStmt(self.parse_expr())

        if k is TokenKind.HALT_STMT:
            self.advance()
            return HaltStmt(self.parse_expr())

        raise LisanParseError(f"Expected statement tag, got {k.value}", tok)

    def parse_expr(self) -> Expr:
        tok = self.advance()
        k = tok.kind

        if k in (TokenKind.NUM_POS, TokenKind.NUM_NEG):
            return IntLit(int(tok.value))  # type: ignore[arg-type]

        if k is TokenKind.BOOL_TRUE:
            return BoolLit(True)

        if k is TokenKind.BOOL_FALSE:
            return BoolLit(False)

        if k is TokenKind.STRING:
            return StrLit(str(tok.value))

        if k is TokenKind.HYBIT_LETTER:
            return HybitLetterLit(str(tok.value))

        if k is TokenKind.HYBIT_WORD:
            return HybitWordLit(str(tok.value))

        if k is TokenKind.VAR_REF:
            return VarRef(str(self.expect(TokenKind.IDENT).value))

        if k in _UNARY_KINDS:
            return UnaryOp(_UNARY_KINDS[k], self.parse_expr())

        if k in _BINARY_KINDS:
            left = self.parse_expr()
            right = self.parse_expr()
            return BinaryOp(_BINARY_KINDS[k], left, right)

        if k is TokenKind.CALL:
            name = str(self.expect(TokenKind.IDENT).value)
            self.expect(TokenKind.BLOCK_BEGIN)
            args: list[Expr] = []
            while self.peek().kind is not TokenKind.BLOCK_END:
                if self.peek().kind is TokenKind.EOF:
                    raise LisanParseError("Unterminated CALL argument list", self.peek())
                args.append(self.parse_expr())
            self.expect(TokenKind.BLOCK_END)
            return CallExpr(name, tuple(args))

        if k is TokenKind.INDEX_GET:
            return IndexGet(self.parse_expr(), self.parse_expr())

        if k is TokenKind.MAT_GET:
            return MatGet(self.parse_expr(), self.parse_expr(), self.parse_expr())

        if k is TokenKind.FIELD_GET:
            base = self.parse_expr()
            sname = str(self.expect(TokenKind.IDENT).value)
            fname = str(self.expect(TokenKind.IDENT).value)
            return FieldGet(base, sname, fname)

        if k is TokenKind.ADDR_OF:
            return AddrOf(str(self.expect(TokenKind.IDENT).value))

        if k is TokenKind.LOAD_EXPR:
            return LoadExpr(self.parse_expr())

        if k is TokenKind.POP_EXPR:
            return PopExpr()

        if k is TokenKind.ALLOC_EXPR:
            return AllocExpr(self.parse_expr())

        if k is TokenKind.STRUCT_NEW:
            return StructNew(str(self.expect(TokenKind.IDENT).value))

        if k in _UART_KINDS:
            return UartExpr(_UART_KINDS[k])

        if k in _CODEX_ARITY:
            op_name, arity = _CODEX_ARITY[k]
            cargs = tuple(self.parse_expr() for _ in range(arity))
            return CodexOp(op_name, cargs)

        raise LisanParseError(f"Expected expression tag, got {k.value}", tok)


def parse_program(source: str, *, strict_no_whitespace: bool = False) -> ProgramAST:
    """Parse a pure 28-letter Hijaiyyah source string into a :class:`ProgramAST`."""
    tokens = tokenize(source, strict_no_whitespace=strict_no_whitespace)
    return _Parser(tokens).parse_program()


# ── Pure 28-Letter Canonical Serializer (`format_hij`) ──────────────────────

def _tag(kind_name: str) -> str:
    return KIND_TO_TAG[kind_name]


def _fmt_type(typ: TypeSpec) -> str:
    if typ.kind == "struct":
        assert typ.struct_name is not None
        return _tag("TYPE_STRUCT") + encode_ident(typ.struct_name)
    return _tag(f"TYPE_{typ.kind.upper()}")


def _fmt_expr(expr: Expr, sep: str) -> str:
    if isinstance(expr, IntLit):
        return encode_numeral(expr.value)
    if isinstance(expr, BoolLit):
        return _tag("BOOL_TRUE" if expr.value else "BOOL_FALSE")
    if isinstance(expr, StrLit):
        return encode_string(expr.value)
    if isinstance(expr, HybitLetterLit):
        return encode_hybit_letter(expr.letter)
    if isinstance(expr, HybitWordLit):
        return encode_hybit_word(expr.letters)
    if isinstance(expr, VarRef):
        return _tag("VAR_REF") + encode_ident(expr.name)
    if isinstance(expr, UnaryOp):
        return _tag(expr.op) + sep + _fmt_expr(expr.operand, sep)
    if isinstance(expr, BinaryOp):
        return sep.join((_tag(expr.op), _fmt_expr(expr.left, sep), _fmt_expr(expr.right, sep)))
    if isinstance(expr, CallExpr):
        parts = [_tag("CALL") + encode_ident(expr.name), _tag("BLOCK_BEGIN")]
        parts.extend(_fmt_expr(a, sep) for a in expr.args)
        parts.append(_tag("BLOCK_END"))
        return sep.join(parts)
    if isinstance(expr, IndexGet):
        return sep.join((_tag("INDEX_GET"), _fmt_expr(expr.base, sep), _fmt_expr(expr.index, sep)))
    if isinstance(expr, MatGet):
        return sep.join((
            _tag("MAT_GET"),
            _fmt_expr(expr.matrix, sep),
            _fmt_expr(expr.row, sep),
            _fmt_expr(expr.col, sep),
        ))
    if isinstance(expr, FieldGet):
        return sep.join((
            _tag("FIELD_GET"),
            _fmt_expr(expr.base, sep),
            encode_ident(expr.struct_name),
            encode_ident(expr.field_name),
        ))
    if isinstance(expr, AddrOf):
        return _tag("ADDR_OF") + encode_ident(expr.name)
    if isinstance(expr, LoadExpr):
        return _tag("LOAD_EXPR") + sep + _fmt_expr(expr.addr, sep)
    if isinstance(expr, PopExpr):
        return _tag("POP_EXPR")
    if isinstance(expr, AllocExpr):
        return _tag("ALLOC_EXPR") + sep + _fmt_expr(expr.words, sep)
    if isinstance(expr, StructNew):
        return _tag("STRUCT_NEW") + encode_ident(expr.struct_name)
    if isinstance(expr, UartExpr):
        rev = {v: k.value for k, v in _UART_KINDS.items()}
        return _tag(rev[expr.op])
    if isinstance(expr, CodexOp):
        parts = [_tag(expr.op)]
        parts.extend(_fmt_expr(a, sep) for a in expr.args)
        return sep.join(parts)
    raise TypeError(f"Unsupported AST expression node: {type(expr)!r}")


def _fmt_block(stmts: Sequence[Stmt], sep: str, nl: str, indent: str) -> str:
    if not stmts:
        return _tag("BLOCK_BEGIN") + sep + _tag("BLOCK_END")
    inner_indent = indent + ("  " if nl else "")
    lines = [_fmt_stmt(s, sep, nl, inner_indent) for s in stmts]
    if nl:
        return (
            _tag("BLOCK_BEGIN")
            + nl
            + nl.join(inner_indent + ln for ln in lines)
            + nl
            + indent
            + _tag("BLOCK_END")
        )
    return _tag("BLOCK_BEGIN") + "".join(lines) + _tag("BLOCK_END")


def _fmt_stmt(stmt: Stmt, sep: str, nl: str, indent: str) -> str:
    if isinstance(stmt, ConstDecl):
        return sep.join((
            _tag("CONST_DECL"), _fmt_type(stmt.typ), encode_ident(stmt.name),
            _fmt_expr(stmt.init, sep),
        ))
    if isinstance(stmt, VarDecl):
        return sep.join((
            _tag("VAR_DECL"), _fmt_type(stmt.typ), encode_ident(stmt.name),
            _fmt_expr(stmt.init, sep),
        ))
    if isinstance(stmt, ArrayDecl):
        return sep.join((
            _tag("ARRAY_DECL"), _fmt_type(stmt.elem_type), encode_ident(stmt.name),
            encode_numeral(stmt.size),
        ))
    if isinstance(stmt, MatrixDecl):
        return sep.join((
            _tag("MATRIX_DECL"), _fmt_type(stmt.elem_type), encode_ident(stmt.name),
            encode_numeral(stmt.rows), encode_numeral(stmt.cols),
        ))
    if isinstance(stmt, AssignStmt):
        return sep.join((_tag("ASSIGN"), encode_ident(stmt.name), _fmt_expr(stmt.value, sep)))
    if isinstance(stmt, IndexAssignStmt):
        return sep.join((
            _tag("INDEX_ASSIGN"), _fmt_expr(stmt.base, sep),
            _fmt_expr(stmt.index, sep), _fmt_expr(stmt.value, sep),
        ))
    if isinstance(stmt, MatAssignStmt):
        return sep.join((
            _tag("MAT_ASSIGN"), _fmt_expr(stmt.matrix, sep),
            _fmt_expr(stmt.row, sep), _fmt_expr(stmt.col, sep), _fmt_expr(stmt.value, sep),
        ))
    if isinstance(stmt, FieldAssignStmt):
        return sep.join((
            _tag("FIELD_ASSIGN"), encode_ident(stmt.base_name),
            encode_ident(stmt.struct_name), encode_ident(stmt.field_name),
            _fmt_expr(stmt.value, sep),
        ))
    if isinstance(stmt, IfStmt):
        return sep.join((
            _tag("IF"), _fmt_expr(stmt.cond, sep),
            _fmt_block(stmt.then_body, sep, nl, indent),
            _fmt_block(stmt.else_body, sep, nl, indent),
        ))
    if isinstance(stmt, WhileStmt):
        return sep.join((
            _tag("WHILE"), _fmt_expr(stmt.cond, sep),
            _fmt_block(stmt.body, sep, nl, indent),
        ))
    if isinstance(stmt, ForStmt):
        return sep.join((
            _tag("FOR"), _fmt_stmt(stmt.init, sep, "", ""),
            _fmt_expr(stmt.cond, sep),
            _fmt_stmt(stmt.step, sep, "", ""),
            _fmt_block(stmt.body, sep, nl, indent),
        ))
    if isinstance(stmt, BreakStmt):
        return _tag("BREAK")
    if isinstance(stmt, ContinueStmt):
        return _tag("CONTINUE")
    if isinstance(stmt, ReturnStmt):
        if stmt.value is None:
            return _tag("RETURN_VOID")
        return _tag("RETURN") + sep + _fmt_expr(stmt.value, sep)
    if isinstance(stmt, ExprStmt):
        return _tag("EXPR_STMT") + sep + _fmt_expr(stmt.expr, sep)
    if isinstance(stmt, StoreStmt):
        return sep.join((
            _tag("STORE_STMT"), _fmt_expr(stmt.addr, sep), _fmt_expr(stmt.value, sep)
        ))
    if isinstance(stmt, PushStmt):
        return _tag("PUSH_STMT") + sep + _fmt_expr(stmt.value, sep)
    if isinstance(stmt, FreeStmt):
        return _tag("FREE_STMT") + sep + _fmt_expr(stmt.ptr, sep)
    if isinstance(stmt, PrintIntStmt):
        return _tag("PRINT_INT") + sep + _fmt_expr(stmt.value, sep)
    if isinstance(stmt, PrintStrStmt):
        return _tag("PRINT_STR") + sep + _fmt_expr(stmt.value, sep)
    if isinstance(stmt, UartPutcStmt):
        return _tag("UART_PUTC") + sep + _fmt_expr(stmt.byte, sep)
    if isinstance(stmt, TryCatchStmt):
        return sep.join((
            _tag("TRY"),
            _fmt_block(stmt.try_body, sep, nl, indent),
            encode_ident(stmt.err_name),
            _fmt_block(stmt.catch_body, sep, nl, indent),
        ))
    if isinstance(stmt, ThrowStmt):
        return _tag("THROW") + sep + _fmt_expr(stmt.code, sep)
    if isinstance(stmt, HaltStmt):
        return _tag("HALT_STMT") + sep + _fmt_expr(stmt.exit_code, sep)
    raise TypeError(f"Unsupported AST statement node: {type(stmt)!r}")


def format_hij(program: ProgramAST, *, compact: bool = True) -> str:
    """Serialize a :class:`ProgramAST` to pure 28-letter Hijaiyyah source.

    When ``compact=True`` (default), the output contains **strictly** the 28
    Hijaiyyah letters with zero whitespace and zero other characters.
    When ``compact=False``, optional visual spaces/newlines are added for
    human readability — still lexing to the exact same token stream.
    """
    sep = "" if compact else " "
    nl = "" if compact else "\n"
    parts: list[str] = [_tag("PROG_BEGIN")]
    for imp in program.imports:
        parts.append(_tag("IMPORT") + sep + encode_ident(imp.module_name))
    for st in program.structs:
        f_parts = [_fmt_type(f.typ) + sep + encode_ident(f.name) for f in st.fields]
        body = (
            _tag("BLOCK_BEGIN")
            + sep
            + sep.join(f_parts)
            + sep
            + _tag("BLOCK_END")
        )
        parts.append(_tag("STRUCT_DEF") + sep + encode_ident(st.name) + sep + body)
    for g in program.globals:
        parts.append(_fmt_stmt(g, sep, nl, ""))
    for fn in program.functions:
        p_parts = [_fmt_type(p.typ) + sep + encode_ident(p.name) for p in fn.params]
        params_s = (
            _tag("BLOCK_BEGIN")
            + sep
            + sep.join(p_parts)
            + sep
            + _tag("BLOCK_END")
        )
        body_s = _fmt_block(fn.body, sep, nl, "")
        parts.append(
            sep.join((_tag("FN_DEF"), _fmt_type(fn.ret_type), encode_ident(fn.name),
                      params_s, body_s))
        )
    for s in program.body:
        parts.append(_fmt_stmt(s, sep, nl, ""))
    parts.append(_tag("PROG_END"))
    return (nl if nl else "").join(parts)


# ── Fluent Programmatic AST Builder (for tests & stdlib/example generation) ──

class HijBuilder:
    """Ergonomic Python builder that constructs valid 100% Hijaiyyah ASTs."""

    @staticmethod
    def prog(
        *,
        imports: Sequence[str] = (),
        structs: Sequence[StructDef] = (),
        globals_: Sequence[ConstDecl | VarDecl | ArrayDecl | MatrixDecl] = (),
        functions: Sequence[FnDef] = (),
        body: Sequence[Stmt] = (),
    ) -> ProgramAST:
        return ProgramAST(
            imports=[ImportDecl(m) for m in imports],
            structs=list(structs),
            globals=list(globals_),
            functions=list(functions),
            body=list(body),
        )

    @staticmethod
    def t(kind: str, struct_name: str | None = None) -> TypeSpec:
        return TypeSpec(kind, struct_name)

    @staticmethod
    def num(v: int) -> IntLit:
        return IntLit(v)

    @staticmethod
    def b(v: bool) -> BoolLit:
        return BoolLit(v)

    @staticmethod
    def s(v: str) -> StrLit:
        return StrLit(v)

    @staticmethod
    def utf8(text: str) -> StrLit:
        """Pack UTF-8 into existing 1-byte string slots. Zero terminates EMITS."""
        if "\x00" in text:
            raise LisanCodecError("NUL cannot appear inside a Lisan string")
        return StrLit(text.encode("utf-8").decode("latin-1"))

    @staticmethod
    def hl(ch: str) -> HybitLetterLit:
        return HybitLetterLit(ch)

    @staticmethod
    def hw(letters: str) -> HybitWordLit:
        return HybitWordLit(letters)

    @staticmethod
    def v(name: str) -> VarRef:
        return VarRef(name)

    @staticmethod
    def un(op: str, operand: Expr) -> UnaryOp:
        return UnaryOp(op, operand)

    @staticmethod
    def bin(op: str, left: Expr, right: Expr) -> BinaryOp:
        return BinaryOp(op, left, right)

    @staticmethod
    def call(name: str, *args: Expr) -> CallExpr:
        return CallExpr(name, tuple(args))

    @staticmethod
    def codex(op: str, *args: Expr) -> CodexOp:
        return CodexOp(op, tuple(args))

    @staticmethod
    def fn(
        ret: str | TypeSpec,
        name: str,
        params: Sequence[Tuple[str | TypeSpec, str]],
        *body: Stmt,
    ) -> FnDef:
        rt = ret if isinstance(ret, TypeSpec) else TypeSpec(ret)
        ps = tuple(
            ParamSpec(pt if isinstance(pt, TypeSpec) else TypeSpec(pt), pn)
            for pt, pn in params
        )
        return FnDef(rt, name, ps, tuple(body))

    @staticmethod
    def struct(name: str, fields: Sequence[Tuple[str | TypeSpec, str]]) -> StructDef:
        fs = tuple(
            FieldSpec(ft if isinstance(ft, TypeSpec) else TypeSpec(ft), fn_)
            for ft, fn_ in fields
        )
        return StructDef(name, fs)
