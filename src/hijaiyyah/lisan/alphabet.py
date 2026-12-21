"""Canonical 28-letter executable alphabet, codecs, and composite tag table.

Separation of concerns (mandatory project rule):
- **Geometry-derived semantics**: Letter ordering 1..28, canonical 18D vectors,
  monoid addition, guards G1-G4 & T1-T2, H*, turning invariants (Theta_hat, U,
  rho, Theta_4), metric quantities (||v||_2^2, d_2^2, <a,b>_14), and native
  opcodes 0xE0..0xFB come unchanged from ``HM-28-v.1.0-HC18D``.
- **Designed syntactic conventions**: Composite 2-letter prefix tags,
  count-prefixed base-28 Hijaiyyah numerals, Alif-terminated identifiers over
  the 27 non-Alif letters, and ``اا``-terminated 2-digit base-28 strings are
  deterministic lexical encodings designed so every program is 100% pure
  28-letter Hijaiyyah and completely independent of whitespace.

Note on letter #27 (Haa):
Tatwil (``U+0640``) is forbidden in pure executable source. Therefore pure
source uses single-codepoint ``ه`` (``U+0647``), which maps bijectively to
Master Table index 27 (``هـ`` in ``HM-28-v.1.0-HC18D``).
"""

from __future__ import annotations

from typing import Dict, Final, Tuple

from hijaiyyah.core.exceptions import HijaiyyahError
from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.hisa.opcodes import OpCode

#: Exact 28 single-codepoint executable Hijaiyyah letters (0..27).
ALPHABET_28: Final[Tuple[str, ...]] = (
    "ا",  # 0  (HM-28:01 Alif)
    "ب",  # 1  (HM-28:02 Ba)
    "ت",  # 2  (HM-28:03 Ta)
    "ث",  # 3  (HM-28:04 Tsa)
    "ج",  # 4  (HM-28:05 Jim)
    "ح",  # 5  (HM-28:06 Ha)
    "خ",  # 6  (HM-28:07 Kha)
    "د",  # 7  (HM-28:08 Dal)
    "ذ",  # 8  (HM-28:09 Dzal)
    "ر",  # 9  (HM-28:10 Ra)
    "ز",  # 10 (HM-28:11 Zay)
    "س",  # 11 (HM-28:12 Sin)
    "ش",  # 12 (HM-28:13 Syin)
    "ص",  # 13 (HM-28:14 Shad)
    "ض",  # 14 (HM-28:15 Dhad)
    "ط",  # 15 (HM-28:16 Tha)
    "ظ",  # 16 (HM-28:17 Zha)
    "ع",  # 17 (HM-28:18 Ain)
    "غ",  # 18 (HM-28:19 Ghain)
    "ف",  # 19 (HM-28:20 Fa)
    "ق",  # 20 (HM-28:21 Qaf)
    "ك",  # 21 (HM-28:22 Kaf)
    "ل",  # 22 (HM-28:23 Lam)
    "م",  # 23 (HM-28:24 Mim)
    "ن",  # 24 (HM-28:25 Nun)
    "و",  # 25 (HM-28:26 Waw)
    "ه",  # 26 (HM-28:27 Haa — single codepoint U+0647, no tatwil)
    "ي",  # 27 (HM-28:28 Ya)
)

ALPHABET_28_STR: Final[str] = "".join(ALPHABET_28)
ALPHABET_28_SET: Final[frozenset[str]] = frozenset(ALPHABET_28)
CHAR_TO_ORD: Final[Dict[str, int]] = {ch: i for i, ch in enumerate(ALPHABET_28)}

#: Optional visual whitespace ignored by Stage 0 (never syntactically significant).
OPTIONAL_WHITESPACE: Final[frozenset[str]] = frozenset((" ", "\t", "\r", "\n"))

#: Canonical native H-ISA letter opcodes 0xE0..0xFB indexed 0..27.
LETTER_OPCODE_BY_CHAR: Final[Dict[str, OpCode]] = {
    ch: OpCode(0xE0 + i) for i, ch in enumerate(ALPHABET_28)
}

LETTER_MNEMONIC_BY_CHAR: Final[Dict[str, str]] = {
    ch: OpCode(0xE0 + i).name for i, ch in enumerate(ALPHABET_28)
}

#: Master Table names aligned with 0..27.
LETTER_NAMES: Final[Tuple[str, ...]] = tuple(e.name for e in MASTER_TABLE.all_entries())

# ── Designed 2-letter composite tag table (disjoint, prefix-free) ──────────
#
# First letter selects the syntactic family:
#   ن (Nun)  : Lexical literals & identifiers (self-delimiting payloads)
#   ص (Shad) : Program structure, modules, declarations, block framing
#   ط (Tha)  : Type specifiers
#   ف (Fa)   : Control flow & side-effect statements
#   ح (Ha)   : Arithmetic & bitwise operators (Polish prefix)
#   ق (Qaf)  : Comparison & logical operators (Polish prefix)
#   م (Mim)  : Variables, calls, containers, memory, stack/heap, UART I/O
#   ك (Kaf)  : Canonical 18D Codex & geometric operators

TAG_TABLE: Final[Dict[str, str]] = {
    # ── Family ن : Literals & Identifiers (8 tags) ──
    "نن": "IDENT",         # نن <r in ب..ي>+ ا
    "نب": "NUM_POS",       # نب <len in ا..ي> <digits in ا..ي>{len+1}
    "نت": "NUM_NEG",       # نت <len in ا..ي> <digits in ا..ي>{len+1}
    "نح": "BOOL_TRUE",     # constant 1
    "نخ": "BOOL_FALSE",    # constant 0
    "نس": "STRING",        # نس (<hi><lo>)* اا   (2-digit base-28 codepoints)
    "نك": "HYBIT_LETTER",  # نك <L in ا..ي>      (exact 1 canonical letter)
    "نم": "HYBIT_WORD",    # نم <len in ا..ي> <L in ا..ي>{len+1}

    # ── Family ص : Program, Modules, Declarations & Delimiters (10 tags) ──
    "صا": "PROG_BEGIN",
    "صي": "PROG_END",
    "صب": "BLOCK_BEGIN",
    "صت": "BLOCK_END",
    "صث": "IMPORT",
    "صج": "CONST_DECL",
    "صح": "VAR_DECL",
    "صخ": "ARRAY_DECL",
    "صد": "MATRIX_DECL",
    "صذ": "STRUCT_DEF",
    "صر": "FN_DEF",

    # ── Family ط : Types (7 tags) ──
    "طا": "TYPE_VOID",
    "طب": "TYPE_INT",
    "طت": "TYPE_BOOL",
    "طث": "TYPE_STR",
    "طج": "TYPE_HYBIT",
    "طح": "TYPE_PTR",
    "طخ": "TYPE_STRUCT",

    # ── Family ف : Statements & Control Flow (20 tags) ──
    "فا": "ASSIGN",
    "فب": "INDEX_ASSIGN",
    "فت": "MAT_ASSIGN",
    "فث": "FIELD_ASSIGN",
    "فج": "IF",
    "فح": "WHILE",
    "فخ": "FOR",
    "فد": "BREAK",
    "فذ": "CONTINUE",
    "فر": "RETURN",
    "فز": "RETURN_VOID",
    "فس": "EXPR_STMT",
    "فش": "STORE_STMT",
    "فص": "PUSH_STMT",
    "فض": "FREE_STMT",
    "فط": "PRINT_INT",
    "فظ": "PRINT_STR",
    "فع": "UART_PUTC",
    "فغ": "TRY",
    "فق": "THROW",
    "فك": "HALT_STMT",

    # ── Family ح : Arithmetic & Bitwise Expressions (12 tags) ──
    "حا": "ADD",
    "حب": "SUB",
    "حت": "MUL",
    "حث": "DIV",
    "حج": "MOD",
    "حط": "NEG",
    "حد": "BIT_AND",
    "حذ": "BIT_OR",
    "حر": "BIT_XOR",
    "حز": "BIT_NOT",
    "حس": "SHL",
    "حش": "SHR",

    # ── Family ق : Comparison & Logical Expressions (9 tags) ──
    "قا": "EQ",
    "قب": "NE",
    "قت": "LT",
    "قث": "LE",
    "قج": "GT",
    "قح": "GE",
    "قد": "LOG_AND",
    "قذ": "LOG_OR",
    "قر": "LOG_NOT",

    # ── Family م : Refs, Calls, Memory, Stack/Heap, UART (14 tags) ──
    "ما": "VAR_REF",
    "مب": "CALL",
    "مت": "INDEX_GET",
    "مث": "MAT_GET",
    "مج": "FIELD_GET",
    "مح": "ADDR_OF",
    "مخ": "LOAD_EXPR",
    "مد": "POP_EXPR",
    "مذ": "ALLOC_EXPR",
    "مر": "STRUCT_NEW",
    "مز": "UART_RX_STATUS",
    "مس": "UART_GETC_POLL",
    "مش": "UART_GETC_TRY",
    "مص": "READ_INPUT",

    # ── Family ك : Canonical 18D Codex & Geometric Operators (17 tags) ──
    "كا": "HLOAD_IDX",
    "كب": "HCADD",
    "كت": "CGET",
    "كث": "CSET",
    "كج": "CZERO",
    "كح": "CEQ",
    "كخ": "HGRD",
    "كد": "HGRD_ASSERT",
    "كذ": "CTHETA",
    "كر": "CU",
    "كز": "CRHO",
    "كس": "CMOD4",
    "كش": "HNRM2",
    "كص": "HDIST",
    "كض": "HDOT",
    "كط": "HPACK",
    "كظ": "HCRC",
}

KIND_TO_TAG: Final[Dict[str, str]] = {kind: tag for tag, kind in TAG_TABLE.items()}

# Compile-time sanity guarantee: bijective tag <-> kind mapping, all tags pure 2-letter Hijaiyyah.
assert len(TAG_TABLE) == len(KIND_TO_TAG), "Duplicate token kind in TAG_TABLE"
assert all(len(t) == 2 and t[0] in ALPHABET_28_SET and t[1] in ALPHABET_28_SET for t in TAG_TABLE)


# ── Error codes shared across evaluator, compiler, and runtime ──────────────
ERR_DIV_ZERO: Final[int] = 1
ERR_BOUNDS: Final[int] = 2
ERR_OOM: Final[int] = 3
ERR_CODEX_RANGE: Final[int] = 4
ERR_GUARD: Final[int] = 5
ERR_COMP_RANGE: Final[int] = 6
ERR_STACK_OVERFLOW: Final[int] = 7
ERR_STACK_UNDERFLOW: Final[int] = 8


class LisanCodecError(HijaiyyahError):
    """Raised on invalid Hijaiyyah alphabet, numeral, identifier, or string encoding."""


def assert_pure_hijaiyyah(source: str, *, allow_whitespace: bool = False) -> None:
    """Validate that ``source`` contains strictly the 28 Hijaiyyah letters.

    When ``allow_whitespace`` is False (default), even spaces and newlines are
    rejected, enforcing the strictest pure-executable invariant.
    """
    for idx, ch in enumerate(source):
        if ch in ALPHABET_28_SET:
            continue
        if allow_whitespace and ch in OPTIONAL_WHITESPACE:
            continue
        raise LisanCodecError(
            f"Forbidden character {ch!r} (U+{ord(ch):04X}) at index {idx}: "
            "pure source allows only the 28 Hijaiyyah letters"
        )


def letter_to_master_index(ch: str) -> int:
    """Map one pure executable letter (``ا..ي``) to Master Table index ``1..28``."""
    if ch not in CHAR_TO_ORD:
        raise LisanCodecError(f"Not one of the 28 executable Hijaiyyah letters: {ch!r}")
    return CHAR_TO_ORD[ch] + 1


def master_index_to_letter(idx: int) -> str:
    """Map Master Table index ``1..28`` to its pure executable letter (``ا..ي``)."""
    if not (1 <= idx <= 28):
        raise LisanCodecError(f"Master Table index out of range 1..28: {idx}")
    return ALPHABET_28[idx - 1]


def canonical_vector(ch: str) -> Tuple[int, ...]:
    """Return the sealed HM-28 18D vector for one pure executable letter."""
    entry = MASTER_TABLE.get_by_index(letter_to_master_index(ch))
    assert entry is not None
    return entry.vector


def canonical_word_vector(letters: str) -> Tuple[int, ...]:
    """Return the monoid sum of canonical HM-28 18D vectors for ``letters``."""
    acc = [0] * 18
    for ch in letters:
        vec = canonical_vector(ch)
        for i in range(18):
            acc[i] += vec[i]
    return tuple(acc)


# ── Base-28 Hijaiyyah Numeral Codec ─────────────────────────────────────────
#
# Representation:
#   non-negative n >= 0:  "نب" + ALPHABET_28[k - 1] + d_1 ... d_k
#   negative     n <  0:  "نت" + ALPHABET_28[k - 1] + d_1 ... d_k   (encodes |n|)
# where 1 <= k <= 28 and each d_i is in ALPHABET_28 (ا=0 .. ي=27).
# Value = sum_{i=1..k} ord_28(d_i) * 28^(k - i).
# Every integer |n| < 28^28 (~3.3 * 10^40) is representable in at most 31 letters.

MAX_NUMERAL_DIGITS: Final[int] = 28


def encode_numeral_digits(n: int) -> str:
    """Encode non-negative integer ``n`` as canonical base-28 Hijaiyyah digits."""
    if n < 0:
        raise LisanCodecError(f"Expected non-negative integer for digit encoding, got {n}")
    if n == 0:
        return ALPHABET_28[0]
    digits: list[str] = []
    cur = n
    while cur > 0:
        cur, rem = divmod(cur, 28)
        digits.append(ALPHABET_28[rem])
    digits.reverse()
    return "".join(digits)


def decode_numeral_digits(digits: str) -> int:
    """Decode non-empty canonical base-28 Hijaiyyah digits to a non-negative integer."""
    if not digits:
        raise LisanCodecError("Empty Hijaiyyah numeral digits")
    value = 0
    for ch in digits:
        if ch not in CHAR_TO_ORD:
            raise LisanCodecError(f"Invalid Hijaiyyah digit {ch!r} (U+{ord(ch):04X})")
        value = value * 28 + CHAR_TO_ORD[ch]
    return value


def encode_numeral(n: int) -> str:
    """Encode signed integer ``n`` into a complete self-delimiting numeral token."""
    if n < 0:
        prefix = "نت"
        digits = encode_numeral_digits(-n)
    else:
        prefix = "نب"
        digits = encode_numeral_digits(n)
    if len(digits) > MAX_NUMERAL_DIGITS:
        raise LisanCodecError(f"Integer requires {len(digits)} base-28 digits (max 28)")
    return prefix + ALPHABET_28[len(digits) - 1] + digits


def decode_numeral(token_text: str) -> int:
    """Decode a complete self-delimiting numeral token (``نب...`` or ``نت...``)."""
    if len(token_text) < 4:
        raise LisanCodecError(f"Truncated Hijaiyyah numeral token: {token_text!r}")
    prefix = token_text[:2]
    if prefix not in ("نب", "نت"):
        raise LisanCodecError(f"Invalid numeral prefix {prefix!r}")
    len_ch = token_text[2]
    if len_ch not in CHAR_TO_ORD:
        raise LisanCodecError(f"Invalid numeral length letter {len_ch!r}")
    count = CHAR_TO_ORD[len_ch] + 1
    digits = token_text[3:]
    if len(digits) != count:
        raise LisanCodecError(f"Expected {count} numeral digits, got {len(digits)}")
    mag = decode_numeral_digits(digits)
    if prefix == "نت":
        if mag == 0:
            raise LisanCodecError("Negative zero numeral 'نت' with value 0 is non-canonical")
        return -mag
    return mag


# ── Identifier Codec (Alif-terminated over 27 non-Alif letters) ─────────────
#
# Representation: "نن" + r_1 ... r_m + "ا", where m >= 1 and each r_i in ب..ي.
# Deterministic, prefix-free, no length counting required for human writers.

IDENT_ROOT_LETTERS: Final[frozenset[str]] = frozenset(ALPHABET_28[1:])  # ب..ي (27 letters)


def encode_ident(name: str) -> str:
    """Encode a pure Hijaiyyah identifier (1+ letters from ``ب..ي``) into ``نن...ا``."""
    if not name:
        raise LisanCodecError("Identifier cannot be empty")
    for ch in name:
        if ch not in IDENT_ROOT_LETTERS:
            if ch == "ا":
                raise LisanCodecError(
                    "Identifier body cannot contain 'ا' (reserved as identifier terminator)"
                )
            raise LisanCodecError(
                f"Invalid identifier letter {ch!r} (U+{ord(ch):04X}); allowed: ب..ي"
            )
    return "نن" + name + "ا"


def decode_ident(token_text: str) -> str:
    """Decode a complete ``نن<root>ا`` identifier token to its bare Hijaiyyah name."""
    if len(token_text) < 4 or not token_text.startswith("نن") or not token_text.endswith("ا"):
        raise LisanCodecError(f"Malformed identifier token: {token_text!r}")
    body = token_text[2:-1]
    for ch in body:
        if ch not in IDENT_ROOT_LETTERS:
            raise LisanCodecError(f"Invalid letter {ch!r} inside identifier body")
    return body


# ── String Codec (2-digit base-28 codepoints terminated by ``اا``) ──────────
#
# Each character with codepoint u in 1..783 is encoded as a 2-letter pair:
#   hi = ALPHABET_28[u // 28]
#   lo = ALPHABET_28[u % 28]
# The pair "اا" (u = 0) terminates the string, matching H-ISA EMITS NUL word 0.
# Full ASCII 1..127 and Latin-1/extended chars up to 783 encode directly.

MAX_STRING_CODEPOINT: Final[int] = 28 * 28 - 1  # 783


def encode_string(text: str) -> str:
    """Encode a string (codepoints ``1..783``) as ``نس(<hi><lo>)*اا``."""
    parts = ["نس"]
    for ch in text:
        code = ord(ch)
        if not (1 <= code <= MAX_STRING_CODEPOINT):
            raise LisanCodecError(
                f"Character {ch!r} (U+{code:04X}) outside string codec "
                f"range 1..{MAX_STRING_CODEPOINT}"
            )
        hi, lo = divmod(code, 28)
        parts.append(ALPHABET_28[hi] + ALPHABET_28[lo])
    parts.append("اا")
    return "".join(parts)


def decode_string(token_text: str) -> str:
    """Decode a complete ``نس(<hi><lo>)*اا`` string token."""
    if len(token_text) < 4 or not token_text.startswith("نس") or not token_text.endswith("اا"):
        raise LisanCodecError(f"Malformed string token: {token_text!r}")
    body = token_text[2:-2]
    if len(body) % 2 != 0:
        raise LisanCodecError("String token payload must have even number of letters")
    chars: list[str] = []
    for i in range(0, len(body), 2):
        hi_ch, lo_ch = body[i], body[i + 1]
        if hi_ch not in CHAR_TO_ORD or lo_ch not in CHAR_TO_ORD:
            raise LisanCodecError(f"Invalid string pair {hi_ch + lo_ch!r}")
        code = CHAR_TO_ORD[hi_ch] * 28 + CHAR_TO_ORD[lo_ch]
        if code == 0:
            raise LisanCodecError("Embedded terminator 'اا' inside string token")
        chars.append(chr(code))
    return "".join(chars)


def encode_hybit_letter(ch: str) -> str:
    """Encode a single canonical letter literal ``نك<L>`` (all 28 letters allowed)."""
    if ch not in ALPHABET_28_SET:
        raise LisanCodecError(f"Invalid canonical Hijaiyyah letter: {ch!r}")
    return "نك" + ch


def encode_hybit_word(letters: str) -> str:
    """Encode a multi-letter canonical Hybit word literal ``نم<len><L_1..L_k>``."""
    if not (1 <= len(letters) <= 28):
        raise LisanCodecError(f"Hybit word literal length must be 1..28, got {len(letters)}")
    for ch in letters:
        if ch not in ALPHABET_28_SET:
            raise LisanCodecError(f"Invalid canonical Hijaiyyah letter in word: {ch!r}")
    return "نم" + ALPHABET_28[len(letters) - 1] + letters


# ── Pre-allocated pure Hijaiyyah identifier helper ──────────────────────────

def make_ident_from_index(index: int, prefix: str = "و") -> str:
    """Generate a deterministic, collision-free identifier body over ``ب..ي``."""
    if index < 0:
        raise ValueError("index must be >= 0")
    if prefix not in IDENT_ROOT_LETTERS:
        raise ValueError(f"prefix must be in ب..ي, got {prefix!r}")
    digits = list(ALPHABET_28[1:])  # 27 symbols
    out: list[str] = []
    cur = index
    while True:
        cur, rem = divmod(cur, len(digits))
        out.append(digits[rem])
        if cur == 0:
            break
    out.reverse()
    return prefix + "".join(out)
