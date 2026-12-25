"""Reproduce the HM28 classification and all ordered HDOT comparisons.

Run from the repository root with python docs/examples/hm28_conformance.py.
Uses the standard library and this checkout. No board or simulator is needed.
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from hijaiyyah.core.guards import guard_check
from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.core.rom import pack_nibbles, unpack_nibbles
from hijaiyyah.hisa.assembler import assemble
from hijaiyyah.hisa.machine import HISAMachine

Vector = tuple[int, ...]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL {message}")


def dot(a: Vector, b: Vector) -> int:
    return sum(x * y for x, y in zip(a[:14], b[:14]))


def main() -> None:
    with (ROOT / "data/hm28.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    entries = MASTER_TABLE.all_entries()
    check(len(rows) == len(entries) == 28, "expected 28 records")
    vectors = []
    profiles = defaultdict(list)
    for index, (row, entry) in enumerate(zip(rows, entries), start=1):
        v = tuple(map(int, row[4:22]))
        check(int(row[0]) == index and tuple(entry.vector) == v, f"row {index}")
        check(guard_check(list(v)), f"constraints at row {index}")
        packed = pack_nibbles(list(v))
        # Independent high-field-first positional sum.
        word = sum(c << (4 * (17 - j)) for j, c in enumerate(v))
        check(packed == word.to_bytes(9, "big"), f"packing at row {index}")
        check(tuple(unpack_nibbles(packed)) == v, f"read-back at row {index}")
        profiles[(v[0], *v[14:17])].append(index)
        vectors.append(v)
    check(len({v[:14] for v in vectors}) == 28, "core uniqueness")
    print("PASS 28 distinct cores, 28 guard checks and 28 ROM round trips")

    expected = {(5, 7): 12, (8, 10): 2, (9, 11): 3, (16, 24): 18}
    merged = {pair for group in profiles.values() for pair in combinations(group, 2)}
    check(len(profiles) == 24 and merged == set(expected), "aggregate profiles")
    for (i, j), m in expected.items():
        a, b = vectors[i-1], vectors[j-1]
        d2 = sum((x-y)**2 for x, y in zip(a[:14], b[:14]))
        check(d2 == 2 and dot(a, a) == dot(b, b) == m, f"geometry {i},{j}")
        check(dot(a, b) == m - 1, f"inner product {i},{j}")
        print(f"PASS rows {i},{j}  d^2={d2}  cosine={Fraction(m-1, m)}")

    for (i, a), (j, b) in product(enumerate(vectors, 1), repeat=2):
        code = assemble(f"HLOAD H1, {i}\nHLOAD H2, {j}\nHDOT R3, H1, H2\nHALT")
        vm = HISAMachine(MASTER_TABLE)
        vm.load_program(code)
        vm.run()
        check(tuple(vm.regs.hreg[1]) == a and tuple(vm.regs.hreg[2]) == b,
              f"HLOAD {i},{j}")
        check(vm.regs.gpr[3] == dot(a, b), f"HDOT {i},{j}")
    print("PASS 784 ordered HDOT results on the H-ISA software machine")


if __name__ == "__main__":
    main()
