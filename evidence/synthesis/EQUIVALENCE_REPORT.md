# Phase P5 — RTL to Synthesized Netlist Formal Equivalence Report

- **Generated (UTC):** `2026-12-25T10:57:30.622514+00:00`
- **Methods:** Unbounded Yosys `equiv_make`/`equiv_induct`, Berkeley ABC FRAIG `cec`, and Berkeley ABC sequential `dsec` (including `aigmap` and sound cycle-0 reset wrapper for FSM-recoded `hcpu_uart_rx`).
- **Technology Model:** Yosys documented `+/gowin/cells_sim.v`; zero silent black-box assumptions.
- **Important Flag Scope Boundary:** Column `GW2A Constrained` uses `synth_gowin -nodsp -noiopads -noalu -nowidelut` and is **NOT the production board netlist** (which uses `rtl/fpga/gowin/Makefile`'s `-nodsp` alone, keeping `ALU`, `MUX2_LUT5..8`, and `IBUF`/`OBUF`). Column **`GW2A Production (-nodsp)`** independently tests the exact production `Makefile` flag `-nodsp` alone per module and reports every `FORMALLY_VERIFIED`, `TIMEOUT`, and `UNPROVEN` result verbatim.
- **Summary:** Generic synthesis: **`21/24` FORMALLY_VERIFIED** · GW2A constrained (non-production flags): **`21/24` FORMALLY_VERIFIED** · **GW2A Production (`-nodsp` only): `19/24` FORMALLY_VERIFIED**.
- **Algebraic Arithmetic Proofs (Lean 3.51.1):** `formal/synthesis/MulShiftAdd.lean` (5 thms, `0 sorry`) + `formal/synthesis/CodexAluExact.lean` (6 per-lane thms, `0 sorry`; 14-lane adder tree & 14-cycle HDOT unproved).
- **Negative Controls (5/5):** NC-1 (`hcpu_controller` Yosys): **`PASS`** · NC-2 (`hcpu_uart_tx` GW2A): **`PASS`** · NC-3a/3b (`hcpu_regfile` Gen/GW2A `abc_dsec_aig`): **`PASS`/`PASS`** · NC-4 (`hcpu_guard` **production `-nodsp`**): **`PASS (NOT EQUIVALENT)`**.

| Module | Role | RTL ↔ Generic | GW2A Constrained (Non-Prod) | GW2A Production (`-nodsp`) | Prod Engine |
|---|---|---|---|---|---|
| `hcpu_writeback` | Pipeline writeback multiplexer | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_forward` | Pipeline data forwarding unit | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_controller` | Pipeline hazard/stall/flush/halt_squash controller | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_guard` | Hardware Six-Guard (G1-G4, T1-T2, U, rho) | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_rom` | Sealed 28-letter Master Table ROM | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_timer` | Hardware free-running counter & compare timer | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_decode` | H-ISA instruction decoder | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_hisab` | HISAB nibble-pack & CRC-32 unit (with hcpu_guard) | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_uart_tx` | UART 8N1 transmitter FSM | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_uart_rx` | UART 8N1 receiver FSM (full FSM recoding enabled) | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec_rst` |
| `hcpu_fetch` | Instruction fetch & pc_valid stage | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_trap` | Trap / supervisor / EPC bypass unit | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_video_timing` | VESA 640x480@60Hz video timing generator | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_font_rom` | 8x16 bitmap glyph font ROM | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **UNPROVEN** | `prod_nodsp_cec` |
| `hcpu_layout_rom` | Dashboard panel geometry layout ROM | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **UNPROVEN** | `prod_nodsp_cec` |
| `hcpu_page_key` | Debounced hardware page-switch controller | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_telemetry` | CPU live telemetry capture unit | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_compositor` | Pixel compositor combinational pipeline | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_cec` |
| `hcpu_text_render` | Character cell text renderer | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_dashboard` | Integrated 6-module HDMI dashboard subsystem | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_regfile` | Core 2,936-bit register file (18x32 GPR + 16x144 H-Reg + 16 hreg_ovf + 8 FLAGS + 32 PC) | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | **FORMALLY_VERIFIED** | `prod_nodsp_dsec` |
| `hcpu_codex_alu` | 18D Hybit Codex ALU (per-lane identities proved; 14-lane adder tree & 14-cycle HDOT unproved) | **TIMEOUT** | **TIMEOUT** | **TIMEOUT** | `prod_nodsp_dsec` |
| `hcpu_mul` | 32-bit shift-add multiplier (algebraic proof in MulShiftAdd.lean) | **TIMEOUT** | **TIMEOUT** | **TIMEOUT** | `prod_nodsp_cec` |
| `hcpu_mmio` | MMIO window, UART RX, Timer & SDIO 1-bit wrapper | **TIMEOUT** | **UNPROVEN** | **UNPROVEN** | `prod_nodsp_dsec` |

## Remaining Unproven / Open Synthesis Obligations

- **Constrained vs Production Netlist:** Proving a module under `-nodsp -noiopads -noalu -nowidelut` does NOT prove the production board netlist (which uses `-nodsp` alone). Only modules marked `FORMALLY_VERIFIED` in the **`GW2A Production (-nodsp)`** column are proved under the production synthesis flag; full-chip `hcpu_gowin_top` monolithic synthesis equivalence remains open.
- `hcpu_mul` (32×32 shift-add) times out on gate-level SAT/SMT; its shift-add exactness mod $2^{32}$ is machine-checked in Lean 3.51.1 (`MulShiftAdd.lean`).
- `hcpu_codex_alu` times out on gate-level SAT/SMT; per-lane identities (`sq8_nibble`, `abs_diff`, `hcadd` carry, `cmod4`) are proved in Lean 3.51.1 (`CodexAluExact.lean`), while the 14-lane adder tree and 14-cycle sequential `HDOT` remain unproved.
- `hcpu_mmio`, `hcpu_memory`/`hcpu_dataram`/`hcpu_text_ram` (`SP`/`SDPX9B` BSRAM), `hcpu_execute`, `hcpu_sdio`, and full `hcpu_top` remain explicitly listed in `evidence/synthesis/UNPROVEN_CELLS.json`.
