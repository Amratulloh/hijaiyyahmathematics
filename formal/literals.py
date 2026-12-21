"""Symbolically execute the real R1 literal emitter over every 32-bit input.

Only the bit-vector operators below are modeled. Unsupported formatting,
new instructions or a change in the path count fail the verification.
"""

from __future__ import annotations

import subprocess

from hijaiyyah.hisa.assembler import assemble_line
from hijaiyyah.lisan.ast_nodes import IntLit, PrintIntStmt
from hijaiyyah.lisan.compiler import _Compiler


def bv(n):
    if type(n) is not int or not 0 <= n < 2**32:
        raise ValueError(n)
    return f"#x{n:08x}"


class Fork(Exception):
    pass


class Word:
    def __init__(self, path, term):
        self.path = path
        self.term = term

    def __and__(self, n):
        return Word(self.path, f"(bvand {self.term} {bv(n)})")

    def __rshift__(self, n):
        return Word(self.path, f"(bvlshr {self.term} {bv(n)})")

    def __le__(self, n):
        return self.path.branch(f"(bvule {self.term} {bv(n)})")

    def __bool__(self):
        return self.path.branch(f"(distinct {self.term} {bv(0)})")

    def __format__(self, fmt):
        if fmt:
            raise ValueError(fmt)
        token = f"symbol{len(self.path.symbols)}"
        self.path.symbols[token] = self.term
        return token


class Path:
    def __init__(self, choices):
        self.choices = choices
        self.conditions = []
        self.symbols = {}

    def branch(self, test):
        i = len(self.conditions)
        if i >= len(self.choices):
            raise Fork()
        choice = self.choices[i]
        self.conditions.append(test if choice else f"(not {test})")
        return choice

    def analyze(self):
        emitter = _Compiler.__new__(_Compiler)
        emitter.lines = []
        emitter._compile_stmt(PrintIntStmt(IntLit(Word(self, "x"))))
        lines = [" ".join(s.replace(",", " ").split()) for s in emitter.lines]
        if lines[-1] != "PRINT R1":
            raise ValueError("Expected one PRINT")
        value = None
        errors = []
        for line in lines[:-1]:
            text, imm = line.rsplit(" ", 1)
            term = self.symbols[imm] if imm in self.symbols else bv(int(imm))
            errors.append(f"(bvugt {term} {bv(4095)})")
            if text == "MOVI R1" and value is None:
                value = term
            elif text == "ORI R1 R1" and value is not None:
                value = f"(bvor {value} {term})"
            elif text == "SHLI R1 R1" and value is not None:
                value = f"(bvshl {value} (bvand {term} {bv(31)}))"
            else:
                raise ValueError(line)
        errors.append(f"(distinct {value} x)")
        return "(and " + " ".join(self.conditions) + ")", "(or " + " ".join(
            errors
        ) + ")"


def query():
    todo = [()]
    paths = []
    while todo:
        choices = todo.pop()
        if len(choices) > 8:
            raise ValueError("Unexpected emitter branching")
        try:
            paths.append(Path(choices).analyze())
        except Fork:
            todo.extend([choices + (True,), choices + (False,)])
    if len(paths) != 7:
        raise ValueError("Expected seven paths")
    cases = ["(not (or " + " ".join(g for g, _ in paths) + "))"]
    cases.extend(f"(and {g} {err})" for g, err in paths)
    return (
        "(set-logic QF_BV)\n(declare-const x (_ BitVec 32))\n(assert (or\n"
        + "\n".join(cases)
        + "\n))\n(check-sat)\n"
    )


def verify():
    for template, base in [
        ("MOVI R1, ", 0x04100000),
        ("ORI R1, R1, ", 0xB7110000),
        ("SHLI R1, R1, ", 0xB9110000),
    ]:
        for n in range(4096):
            if assemble_line(template + str(n)) != (base | n):
                raise ValueError(f"Assembler mismatch at {template}{n}")
    out = subprocess.run(
        ["z3", "-in"],
        input=query(),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    if out.stdout.strip() != "unsat":
        raise ValueError("Uncovered input or bad translation: " + out.stdout)
    return (
        "UNSAT • 7 emitter paths • all 32-bit R1 literals • 12,288 assembler encodings"
    )
