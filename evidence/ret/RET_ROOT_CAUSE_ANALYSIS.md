# RET (0x2F) Root Cause Analysis — HCPU Pipeline Fault-Squash Defect

## 1. Executive Summary

- **Instruction under investigation:** `RET` (opcode `0x2F`, Return from Subroutine) when executed with an empty return stack (`ra_sp == 0`, fault `HC-05`), together with sibling synchronous Execute-stage faults `CALL` overflow (`0x2E`, `ra_sp >= 32`, `HC-04`) and `HLOAD` invalid ROM index (`0x40`, `!rom_valid`, `HC-01`).
- **Observed baseline divergence (reproduced before any fix):**
  - Program (`RET-002`): `MOVI R1, 5 ; RET ; PRINT R1 ; HALT`
  - Independent Reference Model & H-ISA Interpreter (`HISAMachine`) & HVM: **halted (`HC-05`), UART silent (`""`)**
  - Unmodified HCPU RTL (`iverilog` baseline): **printed `5\n` (`0x35 0x0a`)**
  - Physical Tang Nano 20K (`COM7`, pre-fix bitstream `087e3023631b3344...`): **printed `5\n`** (and sentinel `RET-011` printed `1234\n5\n`)
  - Regression control `RET-026` (`MOVI R1, 5 ; HALT ; PRINT R1`): **silent on all engines including physical Tang Nano 20K**, confirming commit `208bf5ce` (`halt_squash`) fixed `HALT` but did **not** close Execute-stage faults (`ra_fault`, `hload_fault`).
- **First divergent clock cycle:** **Cycle 3** of `RET-002` (recorded in `evidence/ret/before/ret_suite_results.json` and waveform `evidence/ret/before/ret-002.vcd`).

## 2. Signal-Level Causal Chain (Proven from Waveform & Trace)

### Baseline Cycle Trace — `RET-002` (`MOVI R1,5 ; RET ; PRINT R1 ; HALT`)

| Cycle | `if_pc` / `if_op` | `id_pc` / `id_op` | `ra_sp` | `ra_uf` / `ra_flt` | `id_is_halt` | `ex_op` / `ex_halt` | `halt_squash` | `if_fl` / `id_fl` | `ex_is_print` | `wb_halt` / `halted` | Event |
|---:|---|---|---:|---|---:|---|---:|---|---:|---|---|
| 1 | `0 / 04 (MOVI)` | `0 / 00 (NOP)` | 0 | `0 / 0` | 0 | `00 / 0` | 0 | `0 / 0` | 0 | `0 / 0` | `MOVI` fetched |
| 2 | `1 / 2F (RET)` | `0 / 04 (MOVI)` | 0 | `0 / 0` | 0 | `00 / 0` | 0 | `0 / 0` | 0 | `0 / 0` | `MOVI` in EX |
| **3** | **`2 / A0 (PRINT)`** | **`1 / 2F (RET)`** | **0** | **`1 / 1`** | **0** | **`04 / 0`** | **0** | **`0 / 0`** | **0** | **`0 / 0`** | **FIRST DIVERGENCE: `ra_flt=1`, but `halt_squash=0`!** |
| 4 | `3 / 01 (HALT)` | **`2 / A0 (PRINT)`** | 0 | `0 / 0` | 0 | `2F / 1` | 1 | `1 / 1` | 0 | `0 / 0` | `PRINT` already entered ID/EX; flush is 1 cycle too late |
| 5 | `0 / 00 (NOP)` | `0 / 00 (NOP)` | 0 | `0 / 0` | 0 | `A0 / 0` | 0 | `0 / 0` | **1** | `1 / 0` | `ex_is_print=1` & `ex_stall=0`: `print_state <= P_CONV (5)` simultaneously with `halted <= 1` |
| 6+ | `0 / 00 (NOP)` | `0 / 00 (NOP)` | 0 | `0 / 0` | 0 | `00 / 0` | 0 | `0 / 0` | 0 | `0 / 1` | CPU halted, but UART FSM runs `P_CONV→P_SEND→P_NEWLN`, transmitting `5\n` |

### Why Every Younger Instruction at `PC+1` Leaked Architectural State

1. **Unwired combinational fault (`rtl/hcpu_execute.v` → `rtl/hcpu_top.v`):**
   - `ra_underflow = id_is_ret && (ra_sp == 0)`, `ra_overflow = id_is_call && (ra_sp >= 32)`, `ra_fault = ra_overflow || ra_underflow`, and `hload_fault = id_is_codex && (id_opcode == OP_HLOAD) && !rom_valid` were all resolved **combinationally in Execute** during cycle 3.
   - However, `hcpu_controller.v`'s `halt_squash = (id_is_halt || ex_is_halt) && !halted` only observed Decode's `id_is_halt` and Execute's **registered** `ex_is_halt` (which only asserts on cycle 4).
2. **No Execute-stage flush (`rtl/hcpu_top.v`):**
   - Because `u_execute` has `.flush(1'b0)`, once the younger instruction (`PC+1`) slipped from IF/ID into ID/EX on posedge `3→4`, asserting `halt_squash` on cycle 4 could only flush `PC+2` and `PC+3` — `PC+1` STILL executed through EX, MEM, and WB!
3. **Unprotected downstream commit paths:**
   - `PRINT R1` (`RET-002`, `RET-010`, `RET-011`, `RET-015`, `RET-018`, `RET-019`, `RET-023`, `RET-025`, `RET-032`): `ex_is_print` triggered `print_state <= P_CONV` on the exact same edge `wb_halt` latched `halted <= 1`, and `print_state` ran to completion.
   - `STORE` (`RET-004`, `RET-031`): `dram_we` asserted on cycle 5, committing illegal RAM writes (`RAM[0x100] = 42`).
   - `MOVI`/`ADD`/`LOAD`/`CSET`/`L_SIN` (`RET-003`, `RET-005`, `RET-006`, `RET-017`, `RET-020`..`RET-022`, `RET-024`, `RET-028`, `RET-029`): `ex_gpr_we`/`ex_hreg_we` propagated through MEM/WB and wrote `u_regfile` even after `halted` rose.
   - `CALL` (`RET-007`): younger `CALL sub` incremented `ra_sp` from `0` to `1` and pushed a return address onto `ra_stack` after `RET` underflow!
4. **Additional audit findings (also fixed):**
   - **Overwrite bug in `rtl/hcpu_execute.v` `[HC-01]`:** On invalid `HLOAD`, `ex_hreg_we <= 1'b0` was overwritten 25 lines later in the same `always` block by `ex_hreg_we <= id_hreg_we`.
   - **Dead duplicate `CALL`/`RET` handlers in `src/hijaiyyah/hisa/machine.py` (lines 1166–1175):** Unreachable legacy branches using `self.regs.push`/`self.regs.pop` (the data stack) existed below the active `self.return_stack` handlers.
   - **Stale comments in `src/hijaiyyah/hisa/opcodes.py`:** `CALL` and `RET` were still commented `(software only)` despite being in `RTL_IMPLEMENTED`.

## 3. Evaluation of All 8 Hypotheses

| # | Hypothesis | Verdict | Evidence |
|---:|---|---|---|
| 1 | `RET` raises `ra_fault`, halt applies after next instruction runs | **CONFIRMED** | `RET-002` trace cyc 3→5 (`ex_is_halt` latches cyc 4, `wb_halt` cyc 5, `halted` cyc 6) |
| 2 | `RET` underflow does not activate `halt_squash` on Execute cycle | **CONFIRMED (PRIMARY CAUSE)** | `hcpu_controller.v` only watched `id_is_halt \|\| ex_is_halt`; `ra_fault` was not wired |
| 3 | Younger `PRINT` reaches Execute/UART before `halted` applies | **CONFIRMED** | `ex_is_print=1` at cyc 5 starts `P_CONV` on exact edge `halted <= 1` |
| 4 | Younger instruction keeps write enables active (`dram_we`, `wb_gpr_we`, `ra_sp`) | **CONFIRMED** | `RET-003`, `RET-004`, `RET-007`, `RET-028`, `RET-029` all failed on baseline |
| 5 | Interpreter & RTL return-stack rules differ | **PARTIAL / CLEANUP** | Active paths matched (`RA_DEPTH=32` dedicated stack), but `machine.py` had dead duplicate data-stack `CALL`/`RET` branches (removed) |
| 6 | Pipeline stall causes repeated fault processing | **REFUTED** | `ra_sp` is gated by `!stall && !ra_fault`; `RET-018`/`RET-019` failed solely due to Hypothesis 2 |
| 7 | Old vs new bitstream/RTL mismatch | **CONFIRMED FOR HISTORICAL BOARD** | Pre-fix bitstream `087e3023...` carried the unfixed RTL (`RET-002` printed `5\n` on COM7) |
| 8 | Loader/UART artifact rather than `PRINT` instruction | **REFUTED** | `RET-026` (`HALT` then `PRINT 5`) was silent on the exact same loader & COM7 port |

## 4. Minimal Fix Applied

1. **`rtl/hcpu_execute.v`**: Export combinational `output wire ex_fault_halt` (`assign ex_fault_halt = ra_fault || hload_fault;`) and gate `ex_gpr_we <= id_gpr_we & ~ex_fault_halt;` / `ex_hreg_we <= id_hreg_we & ~ex_fault_halt;`.
2. **`rtl/hcpu_top.v`**: Wire `.ex_fault_halt(ex_fault_halt)` from `u_execute` and pass `.id_is_halt(id_is_halt | ex_fault_halt)` to `u_controller` (activating `halt_squash`, `pc_stall`, `if_flush`, and `id_flush` on **Cycle 3**, the exact cycle of `RET` underflow / `CALL` overflow / invalid `HLOAD`). Add defense-in-depth `&& !wb_halt && !halted` guard to `print_state == P_IDLE`.
3. **`src/hijaiyyah/hisa/machine.py` & `opcodes.py`**: Remove unreachable duplicate data-stack `CALL`/`RET` block, record explicit `fault_code` (`HC-01`, `HC-04`, `HC-05`, `ILLEGAL`), and update stale comments.

**Cost:** **+0 DFF** (purely combinational wire feeding existing `halt_squash` mux).
