# RET (0x2F) Before vs. After Comparison

## 1. Headline Parity Summary

| Test Program / Scope | Expected (RefModel) | Before Fix — Interpreter | Before Fix — RTL (`iverilog`) | Before Fix — Tang Nano 20K | After Fix — Interpreter / HVM | After Fix — RTL (`iverilog` & Verilator) | After Fix — Tang Nano 20K (`COM7`) |
|---|---|---|---|---|---|---|---|
| `RET-002`: `MOVI R1,5 ; RET ; PRINT R1 ; HALT` | Silent (`""`), `R1=5`, `SP=0`, `HC-05` | Silent (`""`) | **FAIL: printed `5\n`** | **FAIL: printed `5\n`** | **PASS: Silent (`""`)** | **PASS: Silent (`""`)** | **PASS: Silent (`""`) (10/10)** |
| `RET-011`: `PRINT 1234 ; MOVI R1,5 ; RET ; PRINT R1 ; HALT` | Only `1234\n`, `R1=5`, `SP=0`, `HC-05` | `1234\n` | **FAIL: printed `1234\n5\n`** | **FAIL: printed `1234\n5\n`** | **PASS: `1234\n`** | **PASS: `1234\n`** | **PASS: `1234\n` (10/10)** |
| `RET-003`: `MOVI R1,5 ; RET ; MOVI R1,7 ; HALT` | `R1=5` | `R1=5` | **FAIL: `R1=7`** | *(not wire-visible)* | **PASS: `R1=5`** | **PASS: `R1=5`** | *(verified via RTL/SBY)* |
| `RET-004`: `RET ; STORE R1,R5,0x100` | `RAM[0x100]=0` | `RAM[0x100]=0` | **FAIL: `RAM[0x100]=42`** | *(not wire-visible)* | **PASS: `RAM[0x100]=0`** | **PASS: `RAM[0x100]=0`** | *(verified via RTL/SBY)* |
| `RET-007`: `RET ; CALL sub` | `SP=0`, `RS=[]` | `SP=0`, `RS=[]` | **FAIL: `SP=1`, `RS=[3]`** | *(not wire-visible)* | **PASS: `SP=0`, `RS=[]`** | **PASS: `SP=0`, `RS=[]`** | *(verified via RTL/SBY)* |
| `RET-017`: `CALL` depth 33 (`HC-04`) + `MOVI R3,99` | `SP=32`, `R3=0`, Silent | `SP=32`, `R3=0`, Silent | **FAIL: `R3=99`** | *(not run pre-fix)* | **PASS: `SP=32`, `R3=0`, Silent** | **PASS: `SP=32`, `R3=0`, Silent** | **PASS: Silent (`""`) (5/5)** |
| `RET-026`: `MOVI R1,5 ; HALT ; PRINT R1` (control) | Silent (`""`), `R1=5` | Silent (`""`) | PASS: Silent (`""`) | PASS: Silent (`""`) | **PASS: Silent (`""`)** | **PASS: Silent (`""`)** | **PASS: Silent (`""`) (10/10)** |
| `RET-031`: `CALL` overflow (`HC-04`) + `STORE` | `RAM[0x100]=0` | `RAM[0x100]=0` | **FAIL: `RAM[0x100]=666`** | *(not wire-visible)* | **PASS: `RAM[0x100]=0`** | **PASS: `RAM[0x100]=0`** | *(verified via RTL/SBY)* |
| `RET-032`: `HLOAD H0,0` (`HC-01`) + `PRINT R1` | Silent (`""`) | Silent (`""`) | **FAIL: printed `5\n`** | *(not run pre-fix)* | **PASS: Silent (`""`)** | **PASS: Silent (`""`)** | **PASS: Silent (`""`) (5/5)** |
| **Full Matrix (`RET-001`..`RET-032`, 32 cases)** | **32/32 PASS** | **32/32 PASS** | **10/32 PASS, 22 FAIL** | **Before: `RET-002`/`011` FAIL** | **32/32 PASS** | **32/32 PASS (`0 FAIL`)** | **73/73 PASS (10 cases)** |

## 2. Cycle-by-Cycle Pipeline Comparison (`RET-002`)

### Before Fix (`evidence/ret/before/ret-002.vcd`)
- **cyc 3:** `id_op=2F (RET)`, `ra_uf=1`, `ra_flt=1`, **`hsq=0`, `if_fl=0`, `id_fl=0`** — younger `PRINT R1` (`if_op=A0`) is NOT squashed!
- **cyc 4:** `id_op=A0 (PRINT)` enters Execute while `ex_op=2F`, `ex_halt=1`, `hsq=1`.
- **cyc 5:** `ex_op=A0`, **`ex_prt=1`**, `wb_halt=1`, `ex_st=0` — UART FSM starts `P_CONV(5)` on the exact edge `halted <= 1`.
- **cyc 6+:** `halted=1`, yet UART transmits `0x35 0x0a` (`"5\n"`).

### After Fix (`evidence/ret/after/ret-002.vcd`)
- **cyc 3:** `id_op=2F (RET)`, `ra_uf=1`, `ra_flt=1`, **`hsq=1`, `if_fl=1`, `id_fl=1`, `pc_st=1`** — younger `PRINT R1` in IF/ID and `HALT` in IF are IMMEDIATELY squashed to `OP_NOP`!
- **cyc 4:** `id_op=00 (NOP)`, `if_op=00 (NOP)`, `ex_op=2F`, `ex_halt=1`, `wb_gwe=1` (older `MOVI R1, 5` commits cleanly!).
- **cyc 5:** `ex_op=00 (NOP)`, `ex_prt=0`, `wb_halt=1`.
- **cyc 6:** `halted=1`, `R1=5`, `ra_sp=0`, `tx_count=0`, `wire_count=0` (`UART=""`).

*(For post-fix physical Tang Nano 20K measurements across 73 repeated hardware runs, see `RET_FPGA_REPORT.md`.)*
