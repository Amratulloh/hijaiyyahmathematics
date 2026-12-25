# Phase P6 — Placed and Routed Design Equivalence Report

- **Generated (UTC):** `2026-12-24T15:55:27.403363+00:00`
- **Overall Functional Equivalence Status:** `FORMALLY_VERIFIED_PARTIAL`
- **Separation of Concerns:** Functional equivalence (`mapped_netlist ≈ routed_netlist`) is evaluated here independently from timing closure (`TIMING_REPORT.md`).

## 1. Live `nextpnr-himbaechel` Mapped-to-Routed Formal Equivalence (`hcpu_controller` on `GW2AR-LV18QN88C8/I7`)

- **Status:** `FORMALLY_VERIFIED`
- **Mapped JSON SHA-256:** `cca760592708c565e87516cced951ec75f0cc8f3dfd5d93de27dddc4f9d36ce0`
- **Routed JSON SHA-256:** `331382de53b1dee08b4224a148032bf05571373373aeb2c59180fa2b87e77652`
- **Shared LUT Truth Tables Verified:** `7` (mismatches: `0`)
- **Yosys `equiv_make` + `equiv_status -assert`:** `True`
- **Negative Control (1-bit LUT INIT flip in `route.json`):** `PASS (caught by both structural & formal checks)`

## 2. Full-Chip `hcpu_gowin_top` Routed Netlist Status

- **Full-Chip Status:** `ARCHIVED_ONLY / PENDING FULL-CHIP JSON EXPORT` — evidence/ret/after/fpga_build/ preserves loader_ret_fixed.fs, synth.log, timing.log, timing.json, pack.log, program.hex (synth.json/route.json were not archived in the historical RET run; full-chip structural check runs when supplied via --synth-json/--route-json).
