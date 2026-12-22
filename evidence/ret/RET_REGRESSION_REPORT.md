# RET (0x2F) Regression Verification Report

## 1. Scope & Principle

After applying the minimal `RET`/`CALL`/`HLOAD` Execute-fault squash fix (`evidence/ret/after/ret_fix.patch`), regression suites were re-executed across RTL simulation, Verilator, H-ISA/HVM, LISAN, HOM GUI (ID & EN), formal Lean proofs, and canonical HM-28 mathematical constants. All counts reported below are **actual measured counts on this revision** (Git base `4d39c29f84da9229f1236d560e14c54bb7390776` + working-tree RET patch). No failing assertion was disabled or hidden.

---

## 2. Regression Summary Table

| Suite / Target | Command / Runner | Actual Measured Result | Status | Evidence Log |
|---|---|---|---|---|
| **HCPU RTL Full Suite** (`make -C rtl/tb all`) | WSL2 `iverilog` + `vvp` (39 testbenches) | **39/39 PASS, 0 FAIL** (`MAKE_ALL_EXIT=0`) | **PASS** | `evidence/ret/after/rtl_make_all.log` |
| **RET Deterministic Matrix** (`RET-001`..`RET-032`) | `tests/test_ret/run_ret_suite.py --phase after` | **32/32 PASS, 0 FAIL** (Ref/HISA/HVM/RTL/Wire) | **PASS** | `evidence/ret/after/ret_suite_results.json` |
| **RET Verilator Cross-Check** | WSL2 `verilator 5.055` (`run_verilator.sh`) | **18/18 PASS, 0 FAIL** (bit-identical to iverilog) | **PASS** | `evidence/ret/after/verilator_results.txt` |
| **H-ISA, Subroutine & RET Contracts** | `pytest tests/test_ret/test_ret_contracts.py tests/test_integrity/test_subroutine.py tests/test_hisa/` | **769 passed, 1 skipped, 0 failed** (incl. `test_subroutine.py`: **13 passed**) | **PASS** | `evidence/ret/after/pytest_ret_hisa.log` |
| **LISAN 28-Letter Language** (16 core + 3 UART + Minsky + PRINT32 + 28 letters) | `pytest -q tests/test_lisan` | **139 passed, 0 failed** | **PASS** | `evidence/ret/after/pytest_category_breakdown.json` |
| **HOM GUI (ID & EN)** | `pytest -q tests/test_integrity/test_gui_logic.py hom-gui-en/tests` | **68 passed, 3 skipped, 0 failed** (combined with LISAN + author sig: **215 passed, 3 skipped, 0 failed**) | **PASS** | `evidence/ret/after/pytest_regression_full.log` |
| **Author Cryptographic Signature** | `pytest -q tests/test_integrity/test_author_sig.py` | **8 passed, 0 failed** | **PASS** | `evidence/ret/after/pytest_category_breakdown.json` |
| **Formal Lean — RET Model** | `lean.exe formal/ret/RetSemantics.lean` | **10/10 theorems PASS** (`LEAN_EXIT=0`, 0 `sorry`) | **PASS** | `evidence/ret/after/lean_check.log` |
| **Formal Lean — Minsky Universality** | `lean.exe bahasa-hijaiyyah/hasil/formal/Simulation.lean` | **PASS** (`SIM_LEAN_EXIT=0`) | **PASS** | `evidence/ret/after/sim_lean_regression.log` |
| **Canonical HM-28 Constants** | Direct `hijaiyyah.core` verification | `‖بسم‖²=112`, `ΣΘ̂=89`, `ΣU=52`, `Σρ=37`, `Σ‖v‖²=480`, `28/28` guards | **PASS** | `evidence/ret/after/hm28_constants_check.json` |
| **Downstream NUI Derived Parity Model** | `pytest -q tests/test_ai/test_nui_parity.py` | **20 passed, 5 failed** *(pinned to pre-fix RTL SHA/behavior; see §5)* | **EXPECTED DRIFT** | `evidence/ret/after/pytest_category_breakdown.json` |

---

## 3. Detailed Verification of Key RTL Testbenches (`39/39 PASS`)

All 39 Verilog testbenches in `rtl/tb/Makefile` compiled and passed after the `ex_fault_halt` fix:

- **Core, ROM, Guards, Codex, HISAB:** `tb_rom` (30/30), `tb_guard` (34/34), `tb_codex_alu` (6/6), `tb_hisab` (124/124), `tb_hcpu_top` (15/15).
- **Subroutines & Native Letters:** `tb_hcpu_subroutine` (4/4: flat calls=21, nested=111, 8-level recursion=8, unbalanced data stack=3), `tb_hcpu_letters` (3/3: `‖Ba+Sin+Mim‖²=112`, `‖28 huruf‖²=10814`).
- **Gowin Wrapper & UART Loader:** `tb_gowin_top` (2/2: `"112"`, cycle count `0x00001BAC` = `7084` cycles unchanged), `tb_gowin_loader` (PASS), `tb_gowin_loader_nui` (PASS), `tb_hcpu_nui_embedding` (10/10).
- **Traps, Preemption, Kernel, HOS, Shell, HFS, SDIO:** `tb_hcpu_kernel` (8/8), `tb_hcpu_trap` (PASS), `tb_hcpu_trap_hreg` (2/2), `tb_hcpu_branch_trap_race` (1/1), `tb_hcpu_trap_redirect_shadow` (7/7), `tb_hcpu_trap_epc_eret` (10/10), `tb_hcpu_flags_ctx` (6/6), `tb_hcpu_syscall_io` (6/6), `tb_hcpu_emits` (4/4), `tb_hcpu_shell` (12/12), `tb_hcpu_hos` (7/7), `tb_hcpu_hfs_lifecycle` (8/8), `tb_hcpu_hfs_syscall` (9/9), `tb_hcpu_hfs_persist` (6/6), `tb_hcpu_sdio` (14/14), `tb_hcpu_sdio_prog` (9/9), `tb_hcpu_sd_writer` (6/6), `tb_hcpu_prog_load` (7/7), `tb_hcpu_prog_load_multi` (7/7), `tb_hcpu_prog_run` (2/2).
- **Peripherals & Display:** `tb_hcpu_mmio`, `tb_hcpu_timer`, `tb_hcpu_uart_rx`, `tb_hcpu_video_timing` (8/8), `tb_hcpu_text_render` (8/8), `tb_hcpu_telemetry` (6/6), `tb_hcpu_dashboard` (13/13), `tb_hcpu_page_key` (8/8).

---

## 4. Verification Against Historical Benchmarks

| Historical Reference Item | Historical Value | Current Revision Actual Status |
|---|---|---|
| HOM GUI test suite | 36 | **68 passed, 3 skipped** (`test_gui_logic.py` + `hom-gui-en/tests/test_hom_en.py`; 3 skips are optional/headless checks, 0 failures) |
| LISAN test suite | 134 | **139 passed, 0 failed** (`tests/test_lisan/`, covering all 16 core examples, 3 extra UART programs, Minsky, PRINT32, 28 native letters) |
| `‖Ba + Sin + Mim‖²` | 112 | **112** (verified in Python HM-28 core, `tb_hcpu_top`, `tb_hcpu_letters`, `tb_gowin_top`, and Tang Nano 20K `BSM-112`) |
| HM-28 total turns `ΣΘ̂` | 89 | **89** (verified in `evidence/ret/after/hm28_constants_check.json`) |
| HM-28 sum of squared norms `Σ‖v‖²` | 480 | **480** (verified in `evidence/ret/after/hm28_constants_check.json`) |
| Lean Minsky simulation (`Simulation.lean`) | PASS | **PASS** (`SIM_LEAN_EXIT=0`, `bahasa-hijaiyyah/hasil/formal/Simulation.lean`) |
| 12,288 assembler encodings / 7 Z3 literal paths / 11 opcode SAT | Archived external proof bundle | **NOT PRESENT AS LIVE IN-REPO PYTEST TARGET** — these three harnesses are archived in `bahasa-hijaiyyah/hasil/arsip/` (historical snapshot), whereas live in-repo assembler/H-ISA tests (`tests/test_hisa/` + `test_subroutine.py` + `test_ret_contracts.py` = **769 passed, 1 skipped**) and the new `formal/ret/` SBY/Lean suites were executed directly on the post-fix revision. |

---

## 5. Transparent Disclosure on Downstream NUI Derived Artifacts

Running `pytest -q tests/test_ai/test_nui_parity.py` produced **20 passed, 5 failed** (e.g., `test_a_false_opcode_status_is_denied`, `test_the_owner_questions_are_answered_in_his_format`). This is expected and documented:

1. `NUI/parity_model.json` and `NUI/rtl_function.json` are derived JSON models that pin the **pre-fix** SHA-256 fingerprints of `rtl/hcpu_top.v` / `rtl/hcpu_execute.v` and record the pre-fix execution behavior.
2. Per the RET verification contract, no assertion in `test_nui_parity.py` was disabled, and downstream NUI regeneration was intentionally kept out of the RET patch so that NUI reconciliation can be performed cleanly as its own tracked step once the owner approves the RET RTL fix.

---

## 6. Fingerprint Updates Made for Modified `rtl/hcpu_top.v`

Three files explicitly pinned the SHA-256 of `rtl/hcpu_top.v` for PRINT32 / release integrity checks and were updated to recognize the post-fix `rtl/hcpu_top.v` SHA-256 (`ebfaf3e8dd30366daa63277b68148318b39665caa13ac47cad0cab0b001fcad5`):

- `bahasa-hijaiyyah/fpga/print32.py`
- `tests/test_lisan/test_print32.py`
- `hom-gui-en/hom_en/release_en.py`
