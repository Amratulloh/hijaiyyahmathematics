"""Hijaiyyah 28-Letter Programming Language (``bahasa-hijaiyyah`` / ``hijaiyyah.lisan``).

A complete, self-delimiting, whitespace-independent programming language whose
pure executable source alphabet consists strictly of the 28 single-codepoint
Hijaiyyah letters:

    ا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن و ه ي

Canonical mathematical semantics (``HM-28-v.1.0-HC18D``, 18D Hybit monoid,
guards G1-G4 & T1-T2, H*, Vektronometry, Normivektor, Exometric, native letter
opcodes 0xE0-0xFB) are preserved unchanged and bridged directly to the HCPU
execution chain:

    28 Hijaiyyah Letters -> Lexer -> Parser -> AST -> Semantic Analyzer
    -> CellIR -> H-ISA -> HPG1 -> HVM -> HCPU RTL -> Tang Nano 20K FPGA
"""

from __future__ import annotations

from hijaiyyah.lisan.alphabet import (
    ALPHABET_28,
    ALPHABET_28_SET,
    ALPHABET_28_STR,
    TAG_TABLE,
    assert_pure_hijaiyyah,
    decode_ident,
    decode_numeral,
    decode_string,
    encode_ident,
    encode_numeral,
    encode_string,
    letter_to_master_index,
    master_index_to_letter,
)
from hijaiyyah.lisan.ast_nodes import ProgramAST
from hijaiyyah.lisan.compiler import CompiledLisanProgram, compile_program_to_hisa
from hijaiyyah.lisan.evaluator import EvalResult, LisanEvaluator, LisanRuntimeError
from hijaiyyah.lisan.lexer import HijToken, LisanLexError, TokenKind, strip_whitespace, tokenize
from hijaiyyah.lisan.parser import HijBuilder, LisanParseError, format_hij, parse_program
from hijaiyyah.lisan.pipeline import (
    FullChainResult,
    compile_hij,
    evaluate_hij,
    run_full_chain,
)
from hijaiyyah.lisan.semantic import (
    LisanSemanticError,
    SemanticInfo,
    analyze_program,
)

__all__ = [
    "ALPHABET_28",
    "ALPHABET_28_SET",
    "ALPHABET_28_STR",
    "TAG_TABLE",
    "CompiledLisanProgram",
    "EvalResult",
    "FullChainResult",
    "HijBuilder",
    "HijToken",
    "LisanEvaluator",
    "LisanLexError",
    "LisanParseError",
    "LisanRuntimeError",
    "LisanSemanticError",
    "ProgramAST",
    "SemanticInfo",
    "TokenKind",
    "analyze_program",
    "assert_pure_hijaiyyah",
    "compile_hij",
    "compile_program_to_hisa",
    "decode_ident",
    "decode_numeral",
    "decode_string",
    "encode_ident",
    "encode_numeral",
    "encode_string",
    "evaluate_hij",
    "format_hij",
    "letter_to_master_index",
    "master_index_to_letter",
    "parse_program",
    "run_full_chain",
    "strip_whitespace",
    "tokenize",
]
