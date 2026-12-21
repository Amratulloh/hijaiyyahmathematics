"""Check both acceptance and fail-closed behavior independently of the GUI."""

import pytest
from hom_en.refinement import (
    DEMO,
    OutsideFragment,
    specification,
    validate,
    validate_words,
)

from hijaiyyah.lisan.ast_nodes import PrintIntStmt
from hijaiyyah.lisan.parser import HijBuilder as H
from hijaiyyah.lisan.parser import format_hij
from hijaiyyah.lisan.pipeline import compile_hij


def printed(*expressions):
    return format_hij(H.prog(body=[PrintIntStmt(x) for x in expressions]))


def test_compiler_paths():
    values = [
        0,
        4095,
        4096,
        4097,
        0xFFFFFF,
        0x1000000,
        0x1000001,
        0x1000400,
        0x1000401,
        2**32 - 1,
        2**35 + 5000,
        -1,
    ]
    result = validate(printed(*(H.num(n) for n in values)))
    assert result["prints"] == [n % 2**32 for n in values]


def test_order_and_nested_stack():
    expr = H.bin(
        "SUB", H.bin("ADD", H.num(12), H.num(9)), H.bin("SUB", H.num(8), H.num(5))
    )
    assert validate(printed(expr))["prints"] == [18]
    assert validate(DEMO)["prints"] == [0, 4294967294]


@pytest.mark.parametrize(
    "source",
    ["", "صا", DEMO + "ا", DEMO[:-3], printed(H.bin("MUL", H.num(7), H.num(6)))],
)
def test_unsupported(source):
    with pytest.raises(OutsideFragment):
        validate(source)


def test_corrupted_words():
    _, _, macros = specification(DEMO)
    words = compile_hij(DEMO)[2].words_base0
    for i in range(len(words)):
        altered = words.copy()
        altered[i] ^= 1 << 24
        with pytest.raises(ValueError):
            validate_words(macros, altered)
    for altered in (words[:-1], words + [0], words[:21] + [0x04100001] + words[22:]):
        with pytest.raises(ValueError):
            validate_words(macros, altered)
