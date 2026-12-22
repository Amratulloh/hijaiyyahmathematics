# Formal Verification Report — `RET` (0x2F) and `CALL` (0x2E)

## 1. Epistemic Classification of Proofs

Every verification artifact is strictly separated by its formal strength (Rule R2):

| Proof Artifact | Method / Engine | Scope | Epistemic Class | Result |
|---|---|---|---|---|
| `formal/ret/RetSemantics.lean` | **Lean 3.51.1** (core library only) | Universal over all programs $P$, all states $S$, all step counts $n, k \in \mathbb{N}$ (`P1`–`P10`) | **Machine-Checked Mathematical Proof** | **PASS (`10/10` theorems, `exit 0`, 0 `sorry`, only `propext`)** |
| `formal/ret/ret_inductive_prove.sby` | **SymbiYosys + Bitwuzla & Z3** (`mode prove`, k-induction) | Production `hcpu_decode.v + hcpu_execute.v + hcpu_controller.v`, **unbounded** $\forall t \ge 0$ | **Unbounded Inductive RTL Proof** | **PASS (`successful proof by k-induction`, 14s Bitwuzla / 74s Z3)** |
| `formal/ret/ret_top_bmc.sby` | **SymbiYosys + Bitwuzla** (`mode bmc`, depth 12) | Full production `hcpu_top.v` (21 RTL modules), unconstrained 32-bit `imem_data` | **Bounded Model Checking (depth 12)** | **PASS (`62s`, 0 counterexamples)** |
| `formal/ret/ret_top_cover.sby` | **SymbiYosys + Bitwuzla** (`mode cover`, depth 12) | Reachability witnesses on full `hcpu_top.v` | **Cover Reachability Witness** | **PASS (`5/5` covers reached: steps 5, 5, 5, 8, 9)** |
| `formal/ret/ret_top_neg_control.sby` | **SymbiYosys + Bitwuzla** (`mode bmc`, `expect fail`) | Unmodified pre-fix `rtl_before/` checked against identical `hcpu_ret_top_props.vh` | **Negative Control (Sabotage Detection)** | **PASS (`FAIL` caught at step 6 on line 109, counterexample VCD generated)** |
| `tests/test_ret/run_ret_suite.py` & `run_differential.py` | **Icarus Verilog 14.0 & Verilator 5.055** | 32 deterministic + 34 depth sweep + 1,000 RTL random + 10,000 SW random | **RTL Simulation & Differential Testing** | **PASS (`0` divergences)** |
| `tests/test_ret/run_fpga_ret.py` | **Tang Nano 20K (`GW2A(R)-18(C)`)** | Physical silicon over UART `COM7` (bitstream `b1d257dc...`, 30.83 MHz STA PASS) | **Physical FPGA Testing** | **PASS (`73/73` physical board runs, incl. 10/10 `RET-002`, 10/10 `RET-011`)** |

## 2. Property Coverage Matrix (P1–P10)

| Property | Formal Statement | Lean Theorem (`RetSemantics.lean`) | RTL Unbounded k-Induction | Full `hcpu_top` BMC (d=12) | Negative Control (Pre-Fix RTL) |
|---|---|---|---|---|---|
| **P1** | $0 \le \text{SP} \le 32$ | `P1_run_ra_stack_bounds` | **PROVED** | **PASS** | — |
| **P2** | Valid `RET`: `PC' = RS[SP-1]`, `SP' = SP-1` | `P2_valid_ret_correctness` | **PROVED** | **PASS** | — |
| **P3** | `RET` underflow: `HALTED'`, `HC-05`, `SP'=0`, no wrap, no branch | `P3_ret_underflow_safety` | **PROVED** | **PASS** | — |
| **P4** | Fault suppression: zero younger commits after `RET`/`CALL` fault | `P4_ret_underflow_suppresses_all_younger` | **PROVED** | **PASS** | **CAUGHT FAIL (step 6)** |
| **P5** | UART safety: no younger `PRINT`/`EMITS` after `RET` underflow | `P5_uart_safety` | **PROVED** (`id_is_print=0`, `id_is_emits=0`) | **PASS** | **CAUGHT FAIL (step 6)** |
| **P6** | Register safety: no younger GPR/Codex write | `P6_register_safety` | **PROVED** (`id_gpr_we=0`, `id_hreg_we=0`) | **PASS** | **CAUGHT FAIL (step 6)** |
| **P7** | Memory safety: no younger RAM `STORE` | `P7_memory_safety` | **PROVED** (`id_mem_write=0`) | **PASS** | **CAUGHT FAIL (step 6)** |
| **P8** | `CALL` overflow: `HC-04`, `SP'=32`, RS intact, no branch | `P8_call_overflow_safety` | **PROVED** | **PASS** | — |
| **P9** | `HALT` regression safety | `P9_halt_regression_safety` | **PROVED** | **PASS** | — |
| **P10** | Progress: faulting `RET` reaches `halted=1` in 3 non-stalled cycles | `P10_ret_fault_halts_in_3_cycles_and_squashes_younger` | — (checked on full top) | **PASS** (cover reached step 8) | — |

## 3. Lean Axiom Audit (`evidence/ret/after/lean_check.log`)

`#print axioms` on all 10 theorems (`P1`–`P10`) emitted **zero `sorry`**, **zero `admit`**, and **zero custom axioms** — only Lean's standard core propositional extensionality (`propext`).

## 4. Negative Control Proof (R3 Compliance)

Running the **exact same** `formal/ret/hcpu_ret_top_props.vh` against the archived unmodified pre-fix RTL (`evidence/ret/before/rtl_before/`) failed immediately at **step 6**:
- Failed assertion: `hcpu_ret_top_props.vh:109` (`assert(id_opcode == OP_NOP)` on the cycle immediately following `ra_underflow || ra_overflow`).
- Counterexample trace archived at `evidence/ret/before/sby_neg_control/engine_0/trace.vcd`.

This confirms the formal properties are non-vacuous and genuinely detect the exact pre-fix defect.

## 5. Audit Resolution — Early `hcpu_ret_formal.sv` Step-2 Failure vs. Instrumented `hcpu_ret_top_props.vh`

During formal harness development, an initial wrapper (`hcpu_ret_formal.sv`, run in `sby_full_top.log`) recorded **three assertion failures at step 2** (`hcpu_ret_formal.sv:123`, `:124`, `:136`). Root-cause inspection of that log proved the failure was a **formal harness wiring bug, not an RTL bug**:

| Dimension | Obsolete Prototype (`hcpu_ret_formal.sv`, removed) | Validated Proof Harness (`hcpu_ret_top_props.vh` + `hcpu_ret_inductive.sv`) |
|---|---|---|
| Signal observation method | 20 cross-module hierarchical dotted refs (`dut.u_execute.ra_sp`, `dut.branch_taken_w`, etc.) | Explicit `` `ifdef FORMAL `` output ports (`f_ra_sp`, `f_ra_top`, `f_ra_underflow`, `f_ra_overflow`) wired by `run_formal.py` + assertions included natively inside `hcpu_top` |
| Yosys `-formal` warnings | **20× `implicitly declared` + 20× `Wire ... has no driver`** (all observed wires disconnected & unconstrained!) | **0 `implicitly declared` warnings, 0 `has no driver` warnings** |
| Behavior at step 2 | Z3 set arbitrary conflicting values on floating wires → 3 false-negative asserts (`:123`, `:124`, `:136`) and vacuous cover hits at step 2 | Real pipeline transitions checked: `sby_bmc` **PASS** (12 steps), `sby_inductive` **PASS** (unbounded k-induction), `sby_cover` **PASS** (real pipeline steps `5, 5, 5, 8, 9`), `sby_neg_control` catches real bug on pre-fix RTL at **step 6** (`hcpu_ret_top_props.vh:109`) |

**Remediation & Prevention Gate:**
1. Removed the broken `hcpu_ret_formal.sv`, its stale `.sby` configs, and the stale `sby_full_top*` / `pytest_regression_win.log` artifacts from `formal/ret/` and `evidence/ret/after/`.
2. Eliminated all remaining hierarchical dotted references from `formal/ret/hcpu_ret_inductive.sv`.
3. Fixed `tests/test_ret/build_evidence_bundle.py` to bundle the actual passing `sby_bmc` / `sby_cover` / `sby_inductive` logs and cover VCDs (`trace0..4.vcd`) AND added a hard automated **Evidence Validation Gate** in both `formal/ret/run_formal.py` and `build_evidence_bundle.py` that aborts immediately if any SBY log contains `has no driver`, `implicitly declared`, or an unexpected status.

## 6. Explicit Boundaries (What Is NOT Claimed)

- Bounded Model Checking (`depth 12`) on full `hcpu_top` is bounded, not an unbounded whole-chip proof; unbounded proof is established for the `hcpu_decode + hcpu_execute + hcpu_controller` return-stack/squash core via k-induction (`ret_inductive_prove.sby`) and for the abstract architectural/pipeline semantics via Lean 3.51.1 (`RetSemantics.lean`).
- These proofs cover `CALL`/`RET`/`HALT`/`HC-01`/`HC-04`/`HC-05` control-flow and fault-squash properties; they do not constitute a formal verification of unrelated subsystems (SDIO, HDMI, full LISAN compiler, or third-party PnR toolchain).
