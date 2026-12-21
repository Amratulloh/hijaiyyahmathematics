"""Independent source-to-artifact validation for the arithmetic fragment only."""

from __future__ import annotations

from hijaiyyah.lisan.pipeline import run_full_chain

ALPHABET = "ابتثجحخدذرزسشصضطظعغفقكلمنوهي"
DEMO = "صافطحانبخذوطظغعثنبابفطحبنباتنباجصي"
MASK = 0xFFFFFFFF
# R0, FP, evaluation stack, then the seven runtime RAM initializers.
PREFIX = [
    0x04000000,
    0x04E00000,
    0x04F00700,
    0x04100400,
    0x04000000,
    0x31010000,
    0x04100800,
    0x04000000,
    0x31010001,
    0x04100900,
    0x04000000,
    0x31010002,
    0x04100000,
    0x04000000,
    0x31010003,
    0x04000000,
    0x31010004,
    0x04000000,
    0x31010005,
    0x04000000,
    0x31010009,
]


class OutsideFragment(ValueError):
    """No coverage claim for the supplied input."""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def specification(source):
    """Parse an independent prefix grammar. Reject before invoking the compiler."""
    if len(source) > 8192:
        raise OutsideFragment("Source limit is 8192 characters.")
    src = "".join(source.split())
    if not src.startswith("صا") or not src.endswith("صي"):
        raise OutsideFragment("Expected a complete arithmetic PRINT program.")
    pos = 2
    macros = []

    def expression(depth):
        nonlocal pos
        if depth > 64:
            raise OutsideFragment("Expression depth exceeds 64.")
        token = src[pos : pos + 2]
        pos += 2
        if token in ("نب", "نت") and pos < len(src):
            width = ALPHABET.find(src[pos]) + 1
            pos += 1
            digits = src[pos : pos + width]
            if (
                not width
                or len(digits) != width
                or any(c not in ALPHABET for c in digits)
            ):
                raise OutsideFragment("Invalid base-28 numeral.")
            pos += width
            value = 0
            for c in digits:
                value = 28 * value + ALPHABET.index(c)
            value = (value if token == "نب" else -value) & MASK
            macros.append(("literal", value))
            return value
        if token not in ("حا", "حب"):
            raise OutsideFragment(
                "Only base-28 literals and binary ADD or SUB are supported."
            )
        lhs = expression(depth + 1)
        macros.append(("save", 0))
        rhs = expression(depth + 1)
        macros.append(("combine", 0x10134000 if token == "حا" else 0x12134000))
        return (lhs + rhs if token == "حا" else lhs - rhs) & MASK

    events = []
    while src[pos : pos + 2] == "فط":
        pos += 2
        events.append(expression(0))
        macros.append(("emit", 0))
    if not events or src[pos:] != "صي":
        raise OutsideFragment(
            "This checker accepts only one or more arithmetic PRINT statements."
        )
    return src, events, macros


def validate_words(macros, words):
    """Match every word against the macro refinement, including the final HALT."""
    require(words[: len(PREFIX)] == PREFIX, "Runtime initialization changed")
    pos = len(PREFIX)

    def consume(*pattern):
        nonlocal pos
        require(
            words[pos : pos + len(pattern)] == list(pattern),
            f"Unexpected H-ISA at word {pos}",
        )
        pos += len(pattern)

    for name, value in macros:
        if name == "literal":
            require(
                pos < len(words) and words[pos] >> 12 == 0x04100, "Expected MOVI R1"
            )
            result = words[pos] & 4095
            pos += 1
            while pos < len(words) and words[pos] >> 12 in (0xB9110, 0xB7110):
                imm = words[pos] & 4095
                if words[pos] >> 12 == 0xB9110:
                    result = (result << (imm & 31)) & MASK
                else:
                    result |= imm
                pos += 1
            require(result == value, "Literal value mismatch")
        elif name == "save":
            consume(0x3101F000, 0x11FF0001)
        elif name == "combine":
            consume(0x03410000, 0x11FF0FFF, 0x303F0000, value)
        elif name == "emit":
            consume(0xA0010000)
        else:
            raise ValueError("Unknown macro")
    consume(0x01000000)
    require(pos == len(words), "Trailing instructions")


def validate(source, rtl=False):
    src, events, macros = specification(source)
    chain = run_full_chain(
        src, with_rtl=rtl, with_fpga=False, strict_no_whitespace=True
    )
    words = chain.compiled.words_base0
    validate_words(macros, words)
    require(words == chain.compiled.words_base64, "Unexpected relocation")
    package = chain.hpg1_words
    require(package[:6] == [0x48504731, 2, len(words), 0x900, 0x900, 0], "HPG1 header")
    require(
        package[7:] == words and chain.hpg1_raw_ok and chain.hpg1_overlay_ok,
        "HPG1 payload",
    )
    engines = [chain.evaluator, chain.hvm]
    if rtl:
        require(chain.three_way_parity, "Missing RTL or parity mismatch")
        engines.append(chain.rtl)
    uart = "".join(f"{n}\n" for n in events).encode("ascii").hex()
    for engine in engines:
        require(
            engine.halted
            and not engine.error
            and engine.prints == events
            and engine.uart_hex == uart,
            "Unexpected execution or UART trace",
        )
    return {
        "words": len(words),
        "prints": events,
        "hpg1": chain.hpg1_sha256,
        "rtl": rtl,
    }
