"""Codex instructions against scalar sequences on the same simulated HCPU.

    python codex_vs_scalar.py REPO      (REPO = checkout of the public repository)

Each kernel leaves its result in R1. Its cost is the cycle count of the program
minus that of the same program without the kernel. Needs Icarus Verilog.
"""
import csv, json, re, subprocess, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); here = Path(__file__).resolve().parent
sys.path.insert(0, str(repo / "src"))
from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.hisa.assembler import assemble
from hijaiyyah.hisa.machine import HISAMachine
X = {i + 1: list(e.vector) for i, e in enumerate(MASTER_TABLE.all_entries())}
rtl = repo / "rtl"

def programs(a, b):
    regs = [f"HLOAD H1, {a}", f"HLOAD H2, {b}"]
    ram = []
    for base, i in ((0x100, a), (0x110, b)):
        for k in range(14):
            ram += [f"MOVI R4, {X[i][k]}", f"MOVI R5, {base + k}", "STORE R4, R5"]
    ram += ["MOVI R6, 256", "MOVI R7, 272"]
    def cget(dist):
        out = ["MOVI R1, 0"]
        for k in range(14):
            out += [f"CGET R2, H1, {k}", f"CGET R3, H2, {k}"]
            out += (["SUB R2, R2, R3", "MUL R2, R2, R2"] if dist else ["MUL R2, R2, R3"]) + ["ADD R1, R1, R2"]
        return out
    def load(dist):           # the ADD of the previous product fills the load-use slot
        out = ["MOVI R1, 0", "MOVI R2, 0"]
        for k in range(14):
            out += [f"LOAD R3, R6, {k}", f"LOAD R4, R7, {k}", "ADD R1, R1, R2"]
            out += ["SUB R2, R3, R4", "MUL R2, R2, R2"] if dist else ["MUL R2, R3, R4"]
        return out + ["ADD R1, R1, R2"]
    for name, setup, kernel in (
        ("HDOT", regs, ["HDOT R1, H1, H2"]), ("dot, CGET", regs, cget(0)), ("dot, RAM", ram, load(0)),
        ("HDIST", regs, ["HDIST R1, H1, H2"]), ("dist, CGET", regs, cget(1)), ("dist, RAM", ram, load(1))):
        yield name, setup, kernel

def words(lines): return assemble("\n".join(lines + ["HALT"]))
def hvm(w):
    m = HISAMachine(MASTER_TABLE); m.load_program(w); m.run(); return m.regs.gpr[1]

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp); sims = {}
    for profile, dsp in (("with multiplier blocks", 1), ("board profile, no multiplier blocks", 0)):
        ov = tmp / f"ov{dsp}.v"; ov.write_text(f"module ov; defparam tb_parity.u_dut.USE_DSP = {dsp}; endmodule\n")
        sims[profile] = tmp / f"s{dsp}.vvp"
        subprocess.run(["iverilog", "-g2012", f"-I{rtl}", "-s", "tb_parity", "-s", "ov", "-o", str(sims[profile]),
                        str(ov), str(rtl / "tb/tb_parity.v"), *map(str, sorted(rtl.glob("*.v")))], check=True, cwd=rtl)
    def sim(profile, w):
        img = tmp / "p.hex"; img.write_text("\n".join(f"{x:08X}" for x in w) + "\n")
        out = subprocess.run(["vvp", str(sims[profile]), f"+PROGRAM={img.as_posix()}", "+CYCLES=5000"],
                             check=True, capture_output=True, text=True, cwd=rtl).stdout
        assert "HALTED=1" in out
        return int(re.search(r"CYCLES=(\d+)", out)[1]), int(re.search(r"GPR\[1\]=(\w+)", out)[1], 16)
    rows = []
    for a, b in ((5, 7), (2, 22), (1, 27), (21, 28)):
        for name, setup, kernel in programs(a, b):
            want = (sum(x*y for x, y in zip(X[a][:14], X[b][:14])) if "dot" in name.lower()
                    else sum((x-y)**2 for x, y in zip(X[a][:14], X[b][:14])))
            assert hvm(words(setup + kernel)) == want
            for profile in sims:
                c0, _ = sim(profile, words(setup)); c1, r = sim(profile, words(setup + kernel))
                assert r == want, (name, profile, r, want)
                rows.append(dict(pair=f"{a},{b}", kernel=name, profile=profile, instructions=len(kernel), cycles=c1 - c0, result=r))
# the software machine on every ordered pair
n = 0
for a in X:
    for b in X:
        for name, setup, kernel in programs(a, b):
            want = (sum(x*y for x, y in zip(X[a][:14], X[b][:14])) if "dot" in name.lower()
                    else sum((x-y)**2 for x, y in zip(X[a][:14], X[b][:14])))
            assert hvm(words(setup + kernel)) == want; n += 1
with (here / "codex-vs-scalar.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
seen = {}
for r in rows: seen.setdefault((r["kernel"], r["profile"]), set()).add((r["instructions"], r["cycles"]))
for k, v in seen.items(): print(*k, "->", v)
print("software machine programs checked:", n)
