# Phase P2 — Automated Multi-Engine & Physical Board Verification Report

- **Generated (UTC):** `2026-12-25T06:53:37.359664+00:00`
- **Target Hardware:** `Sipeed Tang Nano 20K (GW2AR-LV18QN88C8/I7)` (`COM7`, SRAM `-m` volatile only)
- **Bitstream:** `evidence/ret/after/fpga_build/loader_ret_fixed.fs` (SHA-256 `b1d257dc077f6f0c...`)
- **Board Detected:** `True` | **Live Board Executed:** `True` (`28/28` live physical runs)
- **Suite Summary:** **`28/28` multi-engine PASS** (**`28/28` live on Tang Nano 20K** + `0` software-only LISAN `lisan_evaluator ↔ hvm`)
- **Archived RET 73-Run Replay:** `EMPIRICALLY_VALIDATED` (`73/73` runs) — **Total Physical Runs:** `101`
- **Negative Control (Tampered RET UART Leak Detection):** `PASS`

> **Epistemic Boundary:** Physical board runs establish empirical conformance (`EMPIRICALLY_VALIDATED` / `MEASURED`) for the executed suite and specific bitstream; they are not an unrestricted mathematical proof over all programs or silicon conditions.

| Program ID | Category | Words | Engines Checked | Agree | Board Load (s) | Board Exec (s) |
|---|---|---:|---|---|---:|---:|
| `B01_zero` | `zero` | 3 | `hisa_machine, hvm, physical_board` | `True` | 4.015 | 0.391 |
| `B02_max_u32` | `max_unsigned_32` | 5 | `hisa_machine, hvm, physical_board` | `True` | 4.859 | 0.391 |
| `B03_overflow_wrap` | `arith_overflow` | 6 | `hisa_machine, hvm, physical_board` | `True` | 3.375 | 0.375 |
| `B04_underflow_wrap` | `arith_underflow` | 5 | `hisa_machine, hvm, physical_board` | `True` | 3.297 | 0.375 |
| `B05_nested_call_ret` | `nested_call_ret` | 9 | `hisa_machine, hvm, physical_board` | `True` | 5.031 | 0.391 |
| `B06_invalid_ret_hc05` | `ret_underflow_hc05` | 6 | `hisa_machine, hvm, physical_board` | `True` | 3.265 | 0.375 |
| `B07_halt_squash` | `halt_shadow_squash` | 5 | `hisa_machine, hvm, physical_board` | `True` | 3.438 | 0.391 |
| `B08_branch_loop` | `branch_and_loop` | 8 | `hisa_machine, hvm, physical_board` | `True` | 3.953 | 0.406 |
| `B09_stack_push_pop` | `stack_lifo` | 9 | `hisa_machine, hvm, physical_board` | `True` | 3.719 | 0.39 |
| `B10_mem_store_load` | `memory_rw` | 6 | `hisa_machine, hvm, physical_board` | `True` | 9.016 | 0.391 |
| `B11_bsm_letters` | `hijaiyyah_bsm_112` | 7 | `hisa_machine, hvm, physical_board` | `True` | 3.515 | 0.391 |
| `B12_all_28_letters` | `all_28_letters_theta_89` | 32 | `hisa_machine, hvm, physical_board` | `True` | 4.687 | 0.422 |
| `LISAN_01_hello_world` | `lisan_example` | 84 | `lisan_evaluator, hvm, physical_board` | `True` | 3.937 | 0.86 |
| `LISAN_02_calculator` | `lisan_example` | 270 | `lisan_evaluator, hvm, physical_board` | `True` | 3.672 | 0.718 |
| `LISAN_03_factorial` | `lisan_example` | 232 | `lisan_evaluator, hvm, physical_board` | `True` | 3.547 | 0.656 |
| `LISAN_04_fibonacci` | `lisan_example` | 89 | `lisan_evaluator, hvm, physical_board` | `True` | 3.813 | 0.453 |
| `LISAN_05_nested_branching` | `lisan_example` | 324 | `lisan_evaluator, hvm, physical_board` | `True` | 3.25 | 0.657 |
| `LISAN_06_nested_loops` | `lisan_example` | 261 | `lisan_evaluator, hvm, physical_board` | `True` | 3.765 | 0.641 |
| `LISAN_07_recursion` | `lisan_example` | 847 | `lisan_evaluator, hvm, physical_board` | `True` | 4.406 | 1.312 |
| `LISAN_08_sorting` | `lisan_example` | 863 | `lisan_evaluator, hvm, physical_board` | `True` | 4.594 | 1.281 |
| `LISAN_09_searching` | `lisan_example` | 994 | `lisan_evaluator, hvm, physical_board` | `True` | 3.313 | 2.125 |
| `LISAN_10_matrix_ops` | `lisan_example` | 1398 | `lisan_evaluator, hvm, physical_board` | `True` | 3.485 | 1.765 |
| `LISAN_11_memory_management` | `lisan_example` | 378 | `lisan_evaluator, hvm, physical_board` | `True` | 3.484 | 1.016 |
| `LISAN_12_io_uart` | `lisan_example` | 76 | `lisan_evaluator, hvm, physical_board` | `True` | 3.406 | 0.5 |
| `LISAN_13_codex_ops` | `lisan_example` | 888 | `lisan_evaluator, hvm, physical_board` | `True` | 4.063 | 1.203 |
| `LISAN_14_geometric_ops` | `lisan_example` | 1055 | `lisan_evaluator, hvm, physical_board` | `True` | 3.891 | 1.406 |
| `LISAN_15_all_28_letters` | `lisan_example` | 596 | `lisan_evaluator, hvm, physical_board` | `True` | 7.032 | 1.656 |
| `LISAN_16_minsky_universal` | `lisan_example` | 1552 | `lisan_evaluator, hvm, physical_board` | `True` | 3.469 | 2.703 |
