"""Stage 0 & Stage 1: Unicode firewall and deterministic prefix-free lexer.

Formal properties guaranteed by this module:
1. **Strict 28-letter executable firewall**: Any character outside the 28
   single-codepoint Hijaiyyah letters (``ا..ي``) and optional visual whitespace
   (``' '``, ``'\\t'``, ``'\\r'``, ``'\\n'``) raises :class:`LisanLexError`
   with exact ``(line, col, codepoint)``. This blocks Latin letters, ASCII and
   Arabic-Indic digits, external operators/symbols, punctuation, brackets,
   harakat, tatwil (``U+0640``), ZWJ/ZWNJ/BOM, and directional marks.
2. **Whitespace invariance**: Optional whitespace is stripped *before* lexical
   scanning (while keeping original ``(line, col)`` provenance for errors).
   Therefore for every valid program ``S``:
       ``[(t.kind, t.value) for t in tokenize(S)]``
       ``== [(t.kind, t.value) for t in tokenize(strip_whitespace(S))]``
3. **Deterministic prefix-free scanning**: Every token begins with a unique
   2-letter tag in ``TAG_TABLE`` and consumes a self-delimiting payload in
   strictly linear ``O(n)`` time with zero backtracking and zero lookahead ambiguity.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Final, List, Tuple

from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.lisan.alphabet import (
    ALPHABET_28_SET,
    CHAR_TO_ORD,
    OPTIONAL_WHITESPACE,
    TAG_TABLE,
    decode_ident,
    decode_numeral,
    decode_string,
)


class TokenKind(str, Enum):
    """All token kinds emitted by the Hijaiyyah 28-letter lexer."""

    # Literals & Identifiers
    IDENT = "IDENT"
    NUM_POS = "NUM_POS"
    NUM_NEG = "NUM_NEG"
    BOOL_TRUE = "BOOL_TRUE"
    BOOL_FALSE = "BOOL_FALSE"
    STRING = "STRING"
    HYBIT_LETTER = "HYBIT_LETTER"
    HYBIT_WORD = "HYBIT_WORD"

    # Program, Modules, Declarations & Framing
    PROG_BEGIN = "PROG_BEGIN"
    PROG_END = "PROG_END"
    BLOCK_BEGIN = "BLOCK_BEGIN"
    BLOCK_END = "BLOCK_END"
    IMPORT = "IMPORT"
    CONST_DECL = "CONST_DECL"
    VAR_DECL = "VAR_DECL"
    ARRAY_DECL = "ARRAY_DECL"
    MATRIX_DECL = "MATRIX_DECL"
    STRUCT_DEF = "STRUCT_DEF"
    FN_DEF = "FN_DEF"

    # Types
    TYPE_VOID = "TYPE_VOID"
    TYPE_INT = "TYPE_INT"
    TYPE_BOOL = "TYPE_BOOL"
    TYPE_STR = "TYPE_STR"
    TYPE_HYBIT = "TYPE_HYBIT"
    TYPE_PTR = "TYPE_PTR"
    TYPE_STRUCT = "TYPE_STRUCT"

    # Statements & Control Flow
    ASSIGN = "ASSIGN"
    INDEX_ASSIGN = "INDEX_ASSIGN"
    MAT_ASSIGN = "MAT_ASSIGN"
    FIELD_ASSIGN = "FIELD_ASSIGN"
    IF = "IF"
    WHILE = "WHILE"
    FOR = "FOR"
    BREAK = "BREAK"
    CONTINUE = "CONTINUE"
    RETURN = "RETURN"
    RETURN_VOID = "RETURN_VOID"
    EXPR_STMT = "EXPR_STMT"
    STORE_STMT = "STORE_STMT"
    PUSH_STMT = "PUSH_STMT"
    FREE_STMT = "FREE_STMT"
    PRINT_INT = "PRINT_INT"
    PRINT_STR = "PRINT_STR"
    UART_PUTC = "UART_PUTC"
    TRY = "TRY"
    THROW = "THROW"
    HALT_STMT = "HALT_STMT"

    # Arithmetic & Bitwise
    ADD = "ADD"
    SUB = "SUB"
    MUL = "MUL"
    DIV = "DIV"
    MOD = "MOD"
    NEG = "NEG"
    BIT_AND = "BIT_AND"
    BIT_OR = "BIT_OR"
    BIT_XOR = "BIT_XOR"
    BIT_NOT = "BIT_NOT"
    SHL = "SHL"
    SHR = "SHR"

    # Comparison & Logical
    EQ = "EQ"
    NE = "NE"
    LT = "LT"
    LE = "LE"
    GT = "GT"
    GE = "GE"
    LOG_AND = "LOG_AND"
    LOG_OR = "LOG_OR"
    LOG_NOT = "LOG_NOT"

    # Vars, Calls, Containers, Memory, Stack/Heap, UART
    VAR_REF = "VAR_REF"
    CALL = "CALL"
    INDEX_GET = "INDEX_GET"
    MAT_GET = "MAT_GET"
    FIELD_GET = "FIELD_GET"
    ADDR_OF = "ADDR_OF"
    LOAD_EXPR = "LOAD_EXPR"
    POP_EXPR = "POP_EXPR"
    ALLOC_EXPR = "ALLOC_EXPR"
    STRUCT_NEW = "STRUCT_NEW"
    UART_RX_STATUS = "UART_RX_STATUS"
    UART_GETC_POLL = "UART_GETC_POLL"
    UART_GETC_TRY = "UART_GETC_TRY"
    READ_INPUT = "READ_INPUT"

    # Canonical 18D Codex & Geometric
    HLOAD_IDX = "HLOAD_IDX"
    HCADD = "HCADD"
    CGET = "CGET"
    CSET = "CSET"
    CZERO = "CZERO"
    CEQ = "CEQ"
    HGRD = "HGRD"
    HGRD_ASSERT = "HGRD_ASSERT"
    CTHETA = "CTHETA"
    CU = "CU"
    CRHO = "CRHO"
    CMOD4 = "CMOD4"
    HNRM2 = "HNRM2"
    HDIST = "HDIST"
    HDOT = "HDOT"
    HPACK = "HPACK"
    HCRC = "HCRC"

    EOF = "EOF"


_TAG_TO_KIND: Final[dict[str, TokenKind]] = {
    tag: TokenKind(name) for tag, name in TAG_TABLE.items()
}


class LisanLexError(HijaiyyahError):
    """Raised when source violates the 28-letter firewall or token framing."""

    def __init__(self, message: str, line: int = 1, col: int = 1) -> None:
        self.line = line
        self.col = col
        super().__init__(f"[line {line}, col {col}] {message}")


@dataclass(frozen=True, slots=True)
class HijToken:
    """One self-delimited token produced by the 28-letter lexer."""

    kind: TokenKind
    raw: str
    value: int | str | bool | None
    line: int
    col: int

    def signature(self) -> Tuple[TokenKind, int | str | bool | None]:
        """Whitespace-invariant semantic identity of the token."""
        return (self.kind, self.value)


def _describe_forbidden(ch: str) -> str:
    code = ord(ch)
    if code == 0x0640:
        return "tatwil (U+0640) is forbidden; use bare 'ه' (U+0647) for letter #27"
    if 0x064B <= code <= 0x065F or code == 0x0670:
        return f"Arabic harakat/diacritic (U+{code:04X}) is forbidden"
    if 0x0660 <= code <= 0x0669 or 0x06F0 <= code <= 0x06F9:
        return f"Arabic-Indic digit {ch!r} (U+{code:04X}) is forbidden"
    if ch.isascii() and ch.isdigit():
        return f"Latin/ASCII digit {ch!r} is forbidden"
    if ch.isascii() and ch.isalpha():
        return f"Latin letter {ch!r} is forbidden"
    if code in (0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0xFEFF, 0x00A0):
        return f"Hidden/zero-width/formatting character (U+{code:04X}) is forbidden"
    return f"Forbidden character {ch!r} (U+{code:04X}) outside the 28 Hijaiyyah letters"


def strip_whitespace(source: str, *, strict_no_whitespace: bool = False) -> str:
    """Filter optional visual whitespace while enforcing the 28-letter firewall."""
    out: list[str] = []
    line = 1
    col = 1
    for ch in source:
        if ch in ALPHABET_28_SET:
            out.append(ch)
            col += 1
            continue
        if ch in OPTIONAL_WHITESPACE:
            if strict_no_whitespace:
                raise LisanLexError(
                    f"Whitespace (U+{ord(ch):04X}) disallowed in strict pure mode",
                    line,
                    col,
                )
            if ch == "\n":
                line += 1
                col = 1
            else:
                col += 1
            continue
        raise LisanLexError(_describe_forbidden(ch), line, col)
    return "".join(out)


def _filter_with_positions(
    source: str, *, strict_no_whitespace: bool = False
) -> Tuple[str, List[Tuple[int, int]]]:
    chars: list[str] = []
    positions: list[Tuple[int, int]] = []
    line = 1
    col = 1
    for ch in source:
        if ch in ALPHABET_28_SET:
            chars.append(ch)
            positions.append((line, col))
            col += 1
            continue
        if ch in OPTIONAL_WHITESPACE:
            if strict_no_whitespace:
                raise LisanLexError(
                    f"Whitespace (U+{ord(ch):04X}) disallowed in strict pure mode",
                    line,
                    col,
                )
            if ch == "\n":
                line += 1
                col = 1
            else:
                col += 1
            continue
        raise LisanLexError(_describe_forbidden(ch), line, col)
    return "".join(chars), positions


def tokenize(source: str, *, strict_no_whitespace: bool = False) -> List[HijToken]:
    """Tokenize pure 28-letter Hijaiyyah source in deterministic ``O(n)`` time.

    Args:
        source: Pure Hijaiyyah source text.
        strict_no_whitespace: When True, even spaces/tabs/newlines raise an error.

    Returns:
        List of :class:`HijToken` terminated by ``TokenKind.EOF``.
    """
    stream, pos = _filter_with_positions(source, strict_no_whitespace=strict_no_whitespace)
    n = len(stream)
    i = 0
    tokens: list[HijToken] = []

    while i < n:
        line, col = pos[i]
        if i + 2 > n:
            raise LisanLexError(
                f"Unexpected trailing single letter '{stream[i]}' (tags are 2 letters)",
                line,
                col,
            )
        tag = stream[i : i + 2]
        if tag not in _TAG_TO_KIND:
            raise LisanLexError(f"Unknown 2-letter composite tag '{tag}'", line, col)
        kind = _TAG_TO_KIND[tag]

        if kind is TokenKind.IDENT:
            j = i + 2
            while j < n and stream[j] != "ا":
                j += 1
            if j >= n:
                raise LisanLexError("Unterminated identifier (missing closing 'ا')", line, col)
            raw = stream[i : j + 1]
            if len(raw) < 4:
                raise LisanLexError("Identifier body cannot be empty ('ننا')", line, col)
            ident = decode_ident(raw)
            tokens.append(HijToken(kind, raw, ident, line, col))
            i = j + 1
            continue

        if kind in (TokenKind.NUM_POS, TokenKind.NUM_NEG):
            if i + 3 > n:
                raise LisanLexError(
                    "Truncated Hijaiyyah numeral (missing length letter)", line, col
                )
            count = CHAR_TO_ORD[stream[i + 2]] + 1
            end = i + 3 + count
            if end > n:
                raise LisanLexError(
                    f"Truncated Hijaiyyah numeral (expected {count} digit letters)",
                    line,
                    col,
                )
            raw = stream[i:end]
            val = decode_numeral(raw)
            tokens.append(HijToken(kind, raw, val, line, col))
            i = end
            continue

        if kind is TokenKind.STRING:
            j = i + 2
            found_end = False
            while j + 1 < n:
                pair = stream[j : j + 2]
                if pair == "اا":
                    raw = stream[i : j + 2]
                    val_str = decode_string(raw)
                    tokens.append(HijToken(kind, raw, val_str, line, col))
                    i = j + 2
                    found_end = True
                    break
                j += 2
            if not found_end:
                raise LisanLexError(
                    "Unterminated string literal (missing closing 'اا' pair)",
                    line,
                    col,
                )
            continue

        if kind is TokenKind.HYBIT_LETTER:
            if i + 3 > n:
                raise LisanLexError(
                    "Truncated single-letter Hybit literal (missing letter)",
                    line,
                    col,
                )
            raw = stream[i : i + 3]
            tokens.append(HijToken(kind, raw, stream[i + 2], line, col))
            i += 3
            continue

        if kind is TokenKind.HYBIT_WORD:
            if i + 3 > n:
                raise LisanLexError(
                    "Truncated Hybit word literal (missing length letter)",
                    line,
                    col,
                )
            count = CHAR_TO_ORD[stream[i + 2]] + 1
            end = i + 3 + count
            if end > n:
                raise LisanLexError(
                    f"Truncated Hybit word literal (expected {count} letters)",
                    line,
                    col,
                )
            raw = stream[i:end]
            tokens.append(HijToken(kind, raw, stream[i + 3 : end], line, col))
            i = end
            continue

        if kind is TokenKind.BOOL_TRUE:
            tokens.append(HijToken(kind, tag, True, line, col))
            i += 2
            continue

        if kind is TokenKind.BOOL_FALSE:
            tokens.append(HijToken(kind, tag, False, line, col))
            i += 2
            continue

        tokens.append(HijToken(kind, tag, None, line, col))
        i += 2

    eof_line, eof_col = pos[-1] if pos else (1, 1)
    tokens.append(HijToken(TokenKind.EOF, "", None, eof_line, eof_col))
    return tokens


def whitespace_invariant(source: str) -> bool:
    """Return True iff stripping all optional whitespace yields identical tokens."""
    t_orig = [t.signature() for t in tokenize(source)]
    t_flat = [t.signature() for t in tokenize(strip_whitespace(source))]
    return t_orig == t_flat
