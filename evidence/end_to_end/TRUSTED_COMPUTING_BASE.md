# Trusted Computing Base (TCB) — Hijaiyyah Mathematics Formal Verification

- **Author and Designer:** Maulana Amratulloh
- **Laboratory:** HMCL — Hijaiyyah Mathematical Computing Laboratory
- **Legal Entity:** Amratulloh International Academy Foundation

Every formal proof rests on a clearly bounded Trusted Computing Base. Nothing outside this list is silently assumed:

1. **Proof Checkers & SMT/SAT Solvers:**
   - Lean 3.51.1 kernel (for archived & modular `.lean` proofs).
   - Z3 4.15.5 (`QF_BV` bit-vector solver).
   - Bitwuzla 0.9.1 & SymbiYosys v0.71 (`smtbmc`).
   - Yosys 0.72+34 frontend, `synth_gowin`, `equiv_make`/`equiv_induct`, and `+/gowin/cells_sim.v` gate models.
2. **FPGA Toolchain & Open Device Database:**
   - `nextpnr-himbaechel` 0.11.1-218 static timing delay tables for `GW2AR-LV18QN88C8/I7`.
   - Project Apicula (`gowin_pack`, `gowin_unpack`) `GW2A-18C` fuse database.
3. **Physical Silicon & Hardware Environment (Cannot be proved purely mathematically):**
   - Manufactured Gowin `GW2AR-LV18QN88C8/I7` silicon conformance to its fuse map.
   - Supply voltage, thermal operating envelope, 27 MHz crystal stability, and absence of radiation-induced SEUs.
   - USB-JTAG (`openFPGALoader`) and USB-UART (`COM7`, 115200 8N1) transport fidelity.
