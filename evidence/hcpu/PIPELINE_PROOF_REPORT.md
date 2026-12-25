# Phase P9 — HCPU Pipeline Refinement & Microarchitectural Proof Report

- **Generated (UTC):** `2026-12-24T20:02:25.329947+00:00`
- **Overall Status:** `FORMALLY_VERIFIED_PARTIAL`
- **Solver:** SymbiYosys (`smtbmc bitwuzla`, unbounded `mode prove` + non-vacuity `mode cover`)

## 1. Machine-Checked Hardware Pipeline Properties

| Suite | Modules | Method | Result | Undriven Clean | Time |
|---|---|---|---|---|---:|
| Forwarding & Hazards | `hcpu_forward.v` + `hcpu_controller.v` | Unbounded `mode prove` | **`PASS`** | `True` | `6.36s` |
| Coupled Fetch + Trap | `hcpu_fetch.v` + `hcpu_trap.v` | Unbounded `mode prove` | **`PASS`** | `True` | `5.17s` |
| Non-Vacuity Reachability | `hcpu_fetch.v` + `hcpu_trap.v` (5 covers) | `mode cover` (depth 12) | **`PASS`** | `True` | `4.89s` |
| Full `hcpu_top` RET/CALL | `hcpu_top.v` + `hcpu_memory.v` (P0) | `prove` + `bmc` + `cover` + NC | **`4/4 REPRODUCED`** | `True` | — |

### Coupled `hcpu_fetch.v` + `hcpu_trap.v` Proved Invariants

- **P9.F1–F5 (`hcpu_fetch.v`):** Reset zeroing, 2-cycle redirect/flush shadow (`pc_valid == 0`, `if_pc == 0`, `NOP` on both redirect & warmup cycles), stall freeze, BRAM 2-phase alignment, branch target latch, and reachable invariant `pc_valid -> fetch_valid`.
- **P9.T1–T8 (`hcpu_trap.v`):** Reset in `MODE_SUPER`, 0-NOP same-cycle `TRAP_EPC` bypass on `ERET` (commit `346984d`), 0-NOP same-cycle `TRAP_MODE` privilege drop on `ERET`, non-maskable exceptions (`PRIV`/`MEM`/`SYSCALL`) vs maskable interrupts (`TIMER`/`UART`/`ILLEGAL`), `in_trap` re-entry lock, deterministic lowest-index priority, `MODE_SUPER` escalation, and read-only CSR protection.
- **P9.T6 Coupled Theorem (commit `e7b5a2d`):** During both shadow cycles after any redirect/flush in `hcpu_fetch.v`, `pc_valid == 0` strictly blocks `hcpu_trap.v` from firing a maskable interrupt or latching a spurious `epc = 0`.

## 2. Mandatory Negative Controls (Rule D.16)

- **NC-1 (`hcpu_forward` `SABOTAGE=1`, MEM beats EX priority):** **`PASS (refuted by Bitwuzla)`** (`6.69s`)
- **NC-2 (`hcpu_trap` `SABOTAGE=1`, broken `TRAP_EPC` 0-NOP bypass — reproduces `346984d`):** **`PASS (refuted by Bitwuzla)`** (`5.12s`)
- **NC-3 (`hcpu_fetch+trap` `SABOTAGE=2`, `pc_valid` tied to `1'b1` — reproduces `073b968`):** **`PASS (refuted by Bitwuzla)`** (`5.28s`)

## 3. Lean 3.51.1 Stuttering Refinement Specifications (0 `sorry`/`admit`)

| File | Theorems | Zero `sorry`/`admit` | Lean 3.51.1 Live Kernel |
|---|---:|---|---|
| `formal/pipeline/ArchitecturalState.lean` | 2 | `True` | `PASS` |
| `formal/pipeline/Exceptions.lean` | 3 | `True` | `PASS` |
| `formal/pipeline/Loader.lean` | 3 | `True` | `PASS` |
| `formal/pipeline/Progress.lean` | 1 | `True` | `PASS` |
| `formal/pipeline/Refinement.lean` | 1 | `True` | `PASS` |
| `formal/pipeline/Retirement.lean` | 2 | `True` | `PASS` |

## 4. Remaining Open Obligations

- Full 5-stage monolithic inductive stuttering invariant across all 84 opcodes simultaneously inside `hcpu_top.v` (currently proved compositionally for RET/CALL/halt_squash, forwarding priority, controller hazards, and coupled fetch+trap pc_valid/EPC/MODE/privilege contracts; full-top multi-cycle induction for simultaneous memory/UART/SDIO/trap interleaving remains open).
