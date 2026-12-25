# Phase P5 — RTL to Synthesized Netlist Formal Equivalence Report

- **Generated (UTC):** `2026-12-24T19:39:18.929235+00:00`
- **Methods:** Unbounded Yosys `equiv_make`/`equiv_induct`, Berkeley ABC FRAIG `cec`, and Berkeley ABC sequential `dsec` (including sound cycle-0 reset wrapper for FSM-recoded `hcpu_uart_rx`).
- **Technology Model:** Yosys documented `+/gowin/cells_sim.v` (`synth_gowin -nodsp -noiopads -noalu -nowidelut -family gw2a`); zero silent black-box assumptions.
- **Summary:** Generic synthesis equivalence: **`19/21` FORMALLY_VERIFIED**; GW2A technology-mapped equivalence: **`19/21` FORMALLY_VERIFIED** (`38/42` checks).
- **Algebraic Multiplier Proof:** `formal/synthesis/MulShiftAdd.lean` (`shift_add_eq_mul_mod` & `hcpu_mul_32_exact`) live-checked in **Lean 3.51.1** (`0 sorry`, `0 admit`).
- **Negative Controls:** NC-1 (`hcpu_controller` sabotaged in Yosys `equiv_make`): **`PASS (refuted)`** · NC-2 (`hcpu_uart_tx` sabotaged in ABC `dsec` GW2A): **`PASS (refuted)`**.

| Module | Role | RTL ↔ Generic Synth | Engine | RTL ↔ GW2A Mapped | Engine |
|---|---|---|---|---|---|
| `hcpu_writeback` | Pipeline writeback multiplexer | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_forward` | Pipeline data forwarding unit | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_controller` | Pipeline hazard/stall/flush/halt_squash controller | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_guard` | Hardware Six-Guard (G1-G4, T1-T2, U, rho) | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_rom` | Sealed 28-letter Master Table ROM | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_timer` | Hardware free-running counter & compare timer | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_decode` | H-ISA instruction decoder | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_hisab` | HISAB nibble-pack & CRC-32 unit (with hcpu_guard) | **FORMALLY_VERIFIED** | `abc_fraig_cec` | **FORMALLY_VERIFIED** | `abc_fraig_cec` |
| `hcpu_uart_tx` | UART 8N1 transmitter FSM | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_uart_rx` | UART 8N1 receiver FSM (full FSM recoding enabled) | **FORMALLY_VERIFIED** | `abc_dsec_post_reset` | **FORMALLY_VERIFIED** | `abc_dsec_post_reset` |
| `hcpu_fetch` | Instruction fetch & pc_valid stage | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_trap` | Trap / supervisor / EPC bypass unit | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_video_timing` | VESA 640x480@60Hz video timing generator | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_font_rom` | 8x16 bitmap glyph font ROM | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_layout_rom` | Dashboard panel geometry layout ROM | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `yosys_equiv_induct` |
| `hcpu_page_key` | Debounced hardware page-switch controller | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_telemetry` | CPU live telemetry capture unit | **FORMALLY_VERIFIED** | `yosys_equiv_induct` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_compositor` | Pixel compositor combinational pipeline | **FORMALLY_VERIFIED** | `abc_fraig_cec` | **FORMALLY_VERIFIED** | `abc_fraig_cec` |
| `hcpu_text_render` | Character cell text renderer | **FORMALLY_VERIFIED** | `abc_dsec` | **FORMALLY_VERIFIED** | `abc_dsec` |
| `hcpu_mul` | 32-bit shift-add multiplier (algebraic proof in MulShiftAdd.lean) | **TIMEOUT** | `yosys_equiv_induct` | **TIMEOUT** | `yosys_equiv_induct` |
| `hcpu_mmio` | MMIO window, UART RX, Timer & SDIO 1-bit wrapper | **TIMEOUT** | `yosys_equiv_induct` | **UNPROVEN** | `yosys_equiv_induct` |

## Remaining Unproven / Open Synthesis Obligations

- `hcpu_mul` gate-level 32×32 shift-add SAT equivalence times out in MiniSat/ABC; its algebraic exactness $\sum b_i (a \cdot 2^i) \equiv a \cdot b \pmod{2^{32}}$ is machine-checked in Lean 3.51.1 (`formal/synthesis/MulShiftAdd.lean`).
- `hcpu_mmio`, `hcpu_memory` (`SDPX9B` BSRAM), `hcpu_codex_alu`, `hcpu_regfile`, `hcpu_execute`, `hcpu_dataram`, and full `hcpu_top` remain explicitly listed in `evidence/synthesis/UNPROVEN_CELLS.json`.
