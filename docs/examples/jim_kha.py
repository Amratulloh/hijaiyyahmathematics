"""Reproduce the Jim and Kha example in docs/FROM_LETTERS_TO_HYBIT.md.

    python docs/examples/jim_kha.py          # stages 1 to 4, standard Python only
    python docs/examples/jim_kha.py --rtl    # also simulate the HCPU (Icarus Verilog)

The script exits with an error if any value differs from the documented one.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from hijaiyyah.algebra.vektronometry import inner
from hijaiyyah.core.guards import guard_check
from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.core.rom import pack_nibbles, unpack_nibbles
from hijaiyyah.hisa.assembler import assemble
from hijaiyyah.hisa.machine import HISAMachine

# H0 starts at zero. The letter instruction adds its Codex to H0.
# HLOAD 5 reads Jim, entry 5 of the Master Table, into H1.
PROGRAM = """
    {letter}
    HLOAD H1, 5
    HDOT  R1, H0, H1
    PRINT R1
    HALT
"""


def expect(label: str, actual: object, wanted: object) -> None:
    if actual != wanted:
        raise SystemExit(f"FAIL {label}: got {actual}, expected {wanted}")
    print(f"PASS {label}: {actual}")


def run_rtl(words: list[int]) -> int:
    """Return R1 after the program has run on the simulated HCPU."""
    rtl = ROOT / "rtl"
    sources = sorted(str(path) for path in rtl.glob("*.v"))
    with tempfile.TemporaryDirectory() as folder:
        binary, image = Path(folder, "sim.vvp"), Path(folder, "program.hex")
        image.write_text("\n".join(f"{word:08X}" for word in words) + "\n")
        subprocess.run(
            ["iverilog", "-g2012", f"-I{rtl}", "-s", "tb_parity", "-o", str(binary),
             str(rtl / "tb" / "tb_parity.v"), *sources],
            check=True, cwd=rtl,
        )
        output = subprocess.run(
            ["vvp", str(binary), f"+PROGRAM={image.as_posix()}", "+CYCLES=5000"],
            check=True, cwd=rtl, capture_output=True, text=True,
        ).stdout
    match = re.search(r"GPR\[1\]=([0-9A-Fa-f]{8})", output)
    if "HALTED=1" not in output or match is None:
        raise SystemExit("FAIL RTL: the simulated processor did not finish")
    return int(match.group(1), 16)


def main() -> None:
    letters = {entry.char: entry for entry in MASTER_TABLE.all_entries()}
    jim, kha = letters["ج"], letters["خ"]
    a, b = list(jim.vector), list(kha.vector)

    expect("1 Shape    Jim (Na, Nb, Nd)", (jim.na, jim.nb, jim.nd), (0, 1, 0))
    expect("1 Shape    Kha (Na, Nb, Nd)", (kha.na, kha.nb, kha.nd), (1, 0, 0))

    difference = [x - y for x, y in zip(a, b)]
    expect("2 Math     N(Jim) - N(Kha)", tuple(difference[1:4]), (-1, 1, 0))
    expect("2 Math     squared distance", sum(d * d for d in difference[:14]), 2)
    expect("2 Math     inner products", (inner(jim, jim), inner(kha, jim)), (12, 11))

    for name, vector, record in (
        ("Jim", a, "30 10 01 00 01 00 00 11 10"),
        ("Kha", b, "31 00 01 00 01 00 00 11 10"),
    ):
        packed = pack_nibbles(vector)
        expect(f"3 Hybit    {name} in 72 bits", packed.hex(" "), record)
        expect(f"3 Hybit    {name} unpacks and passes the guards",
               (unpack_nibbles(packed) == vector, guard_check(vector)), (True, True))

    for mnemonic, opcode, product in (("L_JIM", 0xE4, 12), ("L_KHA", 0xE6, 11)):
        words = assemble(PROGRAM.format(letter=mnemonic))
        expect(f"4 Program  {mnemonic} opcode", hex(words[0] >> 24), hex(opcode))
        machine = HISAMachine(MASTER_TABLE)
        machine.load_program(words)
        machine.run()
        expect(f"4 Program  {mnemonic} then HDOT", machine.regs.gpr[1], product)
        if "--rtl" in sys.argv[1:]:
            expect(f"5 Hardware {mnemonic} on simulated HCPU", run_rtl(words), product)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
