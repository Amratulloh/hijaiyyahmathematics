# Phase P6 — Placed and Routed Design Equivalence Report

- **Generated (UTC):** `2026-12-25T11:04:41.118136+00:00`
- **Overall Functional Equivalence Status:** `FORMALLY_VERIFIED_PARTIAL`
- **Separation of Concerns:** Functional equivalence (`mapped_netlist ≈ routed_netlist`) is evaluated here independently from timing closure (`TIMING_REPORT.md`).

## 1. Live `nextpnr-himbaechel` Mapped-to-Routed Formal Equivalence (`hcpu_controller` on `GW2AR-LV18QN88C8/I7`)

- **Status:** `FORMALLY_VERIFIED` (**VF — Scoped Formal Proof**)
- **Mapped JSON SHA-256:** `cca760592708c565e87516cced951ec75f0cc8f3dfd5d93de27dddc4f9d36ce0`
- **Routed JSON SHA-256:** `e7b0f3ce5340214ec2b5870284d1dc3234fd5f25bdfa4c45648d63e0d1143913`
- **Shared LUT Truth Tables Verified:** `7` (mismatches: `0`)
- **Yosys `equiv_make` + `equiv_status -assert`:** `True`
- **Negative Control (1-bit LUT INIT flip in `route.json`):** `PASS (caught by both structural & formal checks)`

## 2. Full-Chip `hcpu_gowin_top` Structural & Timing Consistency Check (**NOT Formal Equivalence**)

- **Epistemic Classification:** `STRUCTURAL_AND_TIMING_CHECK_NOT_FORMAL_EQUIVALENCE (DP / CC)` — **this structural/connectivity & STA audit is NOT a formal equivalence proof**.
- **Production Synthesis Flags:** `synth_gowin -nodsp (production Makefile flags)` on `GW2AR-LV18QN88C8/I7 (GW2A-18C)`.
- **Mapped `synth.json` SHA-256:** `66aabc60c6b639ccfcd05df12058abbf49605eff35abbcaed6911aba21054f15`
- **Routed `route.json` SHA-256:** `16c5ed08d2158083d88a6fdc726ae518c4dc03665efe4bc685e0786d57521b72`
- **Structural Port & LUT/BSRAM Consistency:** `ports_match=True` (`8==8`), **`13775` shared LUT INITs checked (`0` mismatches, `0` missing)**, **`8` initialized BSRAM `INIT_RAM_*` checked (`0` mismatches)**.
- **Fresh Full-Chip Post-Route STA:** `Fmax = 31.47 MHz` vs `27.0 MHz` target (`PASS`, worst delay `31.78 ns`).
- **Full-Chip Negative Control (1-bit LUT INIT flip on `led_OBUF_O_1_I_LUT1_F`):** `PASS (caught)`.
- **Open Formal Obligation:** Full-chip sequential formal miter equivalence (`mapped_netlist == routed_netlist` over all ~15,885 LUT4s and 18 BSRAMs) remains OPEN.
