# RET (0x2F) Reproducibility Guide

This document records the exact environment, commit identity, file SHA-256 checksums, random seeds, and step-by-step commands required to independently reproduce every verification claim in the `HCPU-RET-Verification-Evidence.zip` package.

---

## 1. Repository & Toolchain Identity

- **Base Git Commit (`HEAD`):** `4d39c29f84da9229f1236d560e14c54bb7390776`
- **Host OS:** Windows 10 (`10.0.19045-SP0`) + WSL2 Linux (native ext4 workspace `/root/matematikahijaiyyah`)
- **Python (Windows):** `3.11.0rc2`
- **Python (WSL2):** `3.14.4` (`/root/venv-hijaiyyah/bin/python3`)
- **Icarus Verilog:** `14.0 (devel) (s20260301-1663-geace79c57-dirty)`
- **Verilator (WSL2):** `5.055 devel`
- **Yosys:** `0.72+34 (git sha1 f91aacab1)`
- **SymbiYosys (`sby`):** `v0.71-7-gb21f778`
- **SMT Solvers:** `Bitwuzla` (OSS CAD Suite) and `Z3 4.15.5 (64-bit)`
- **Lean Theorem Prover:** `Lean 3.51.1 (commit cce7990ea86a, Release)`
- **FPGA PnR & Packer (WSL2):** `nextpnr-himbaechel 0.11.1` (`--router router2`) + `gowin_pack` (`GW2A-18C`)
- **FPGA Programmer:** `openFPGALoader v1.2.0` (volatile SRAM `-m` mode only)

---

## 2. Modified Production Files (Before vs. After SHA-256)

| File | Pre-Fix Baseline SHA-256 | Post-Fix SHA-256 |
|---|---|---|
| `rtl/hcpu_execute.v` | `7d07cf6e8d43fe28e25036ee70816ab06ca274bd226d31dcb9ea69802fc7bb19` | `6f6dc836b69c750728b66f9aca5ac0c5825de3319eb1afa8e7a6283acbb2e144` |
| `rtl/hcpu_top.v` | `6e54eeab88636fbf87c96e1d644870fcd34fca60e029ac1ab783a445f37b9a0f` | `ebfaf3e8dd30366daa63277b68148318b39665caa13ac47cad0cab0b001fcad5` |
| `src/hijaiyyah/hisa/machine.py` | `23ae5ee339ea8e284c71b982e9d8ed0a74d708a66bb4e6dfe652b0094c94cd66` | `290ddc7d06f23656bb68b4b45d57c8c11f13cb16f6b90fc418f5122593a460a9` |
| `src/hijaiyyah/hisa/opcodes.py` | `fe14b082cb193cb5903f72bc209ddbd91556dff0199bbd275b1a760146e915dc` | `d4812a8ba71c30f905ce9aa13b48fd88454ed9d274968d13931438ee658df7ec` |
| `loader_ret_fixed.fs` (Tang Nano 20K) | `087e3023631b3344051222e3eff9e8bbf3c25235b15c835c7c479210a5a5f053` *(pre-fix)* | `b1d257dc077f6f0c4360cd3ad22ceca038540a8395ede5492e1eddd7585c1cfd` |

The surgical patch from pre-fix baseline to post-fix RTL/Python is archived in `evidence/ret/after/ret_fix.patch`, and the unmodified pre-fix RTL snapshot is preserved verbatim in `evidence/ret/before/rtl_before/`.

---

## 3. Exact Reproduction Commands

### A. Deterministic 32-Case Suite (`RET-001`..`RET-032`) + VCD Waveforms

```powershell
# Post-fix full 32-case reproduction (RefModel vs HISAMachine vs HVM vs Icarus Verilog + Wire Decoder)
$env:PYTHONPATH = "src"
python tests/test_ret/run_ret_suite.py --phase after --vcd-cases RET-002 RET-004 RET-011 RET-017
```

*(Pre-fix baseline results and counterexample VCDs are preserved in `evidence/ret/before/` and can be re-run against `evidence/ret/before/rtl_before/`.)*

### B. Verilator 5.055 Cross-Simulator Verification (WSL2)

```bash
bash tests/test_ret/run_verilator.sh
```

### C. Formal Verification (Lean 3.51.1 + SymbiYosys/Bitwuzla + Negative Control)

```powershell
# 1. Lean 3.51.1 machine-checked proof (10 theorems P1-P10, 0 sorry)
lean.exe formal/ret/RetSemantics.lean

# 2. SymbiYosys k-induction, full-top BMC (depth 12), cover (5/5), and negative control on pre-fix RTL
python formal/ret/run_formal.py
```

### D. Reproducible Differential Testing (Fixed Seeds)

- **Software random seed:** `SEED_SW = 2026122201` (`10,000` programs, RefModel vs `HISAMachine` vs `HVM`)
- **RTL random seed:** `SEED_RTL = 2026122202` (`1,000` programs, RefModel vs `HISAMachine` vs Icarus Verilog + Wire Decoder)
- **Depth sweep:** `0..33` (`34` depths covering `HC-05` at 0, valid `1..32`, and `HC-04` at 33)

```powershell
$env:PYTHONPATH = "src"
python tests/test_ret/run_differential.py --sw-count 10000 --rtl-count 1000 --seed-sw 2026122201 --seed-rtl 2026122202
```

### E. Tang Nano 20K Bitstream Build & Physical Board Verification

```bash
# 1. Synthesize, place-and-route (27 MHz constraint), and pack volatile bitstream in WSL2
bash evidence/ret/after/build_fpga.sh
bash evidence/ret/after/route_fpga.sh
```

```powershell
# 2. Load volatile SRAM ONLY (-m) and execute 73 repeated physical runs on Tang Nano 20K
$env:PYTHONPATH = "src"
python tests/test_ret/run_fpga_ret.py --bitstream evidence/ret/after/fpga_build/loader_ret_fixed.fs
```

### F. Regression Suites

```bash
# Full 39-testbench RTL regression in WSL2
make -C /root/matematikahijaiyyah/rtl/tb all
```

```powershell
$env:PYTHONPATH = "src"
pytest -q tests/test_ret/test_ret_contracts.py tests/test_integrity/test_subroutine.py tests/test_hisa/
pytest -q tests/test_lisan/ hom-gui-en/tests tests/test_integrity/test_gui_logic.py tests/test_integrity/test_author_sig.py
lean.exe bahasa-hijaiyyah/hasil/formal/Simulation.lean
```

### G. Checksum Verification

```powershell
python -c "
import hashlib
from pathlib import Path
root = Path('.')
ok = fail = 0
for line in Path('evidence/ret/SHA256SUMS').read_text(encoding='utf-8').splitlines():
    if not line.strip(): continue
    h, rel = line.split('  ', 1)
    actual = hashlib.sha256((root / rel).read_bytes()).hexdigest()
    if actual == h: ok += 1
    else: fail += 1; print('MISMATCH:', rel)
print(f'SHA256SUMS verified: {ok} OK, {fail} FAIL')
"
```
