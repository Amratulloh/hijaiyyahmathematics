# Phase P7 — Bitstream Semantic Configuration Validation Report

- **Generated (UTC):** `2026-12-25T11:05:35.020052+00:00`
- **Overall Status:** `FORMALLY_VERIFIED_PARTIAL`

## 1. Physical Bitstream Audit (`evidence/ret/after/fpga_build/loader_ret_fixed.fs`)

- **SHA-256:** `b1d257dc077f6f0c4360cd3ad22ceca038540a8395ede5492e1eddd7585c1cfd` (`7,261,512` bytes)
- **GW2A-18C IDCODE (`0x0000081B`) Present:** `True`
- **Configuration Scanline Frames:** `2110/2110` non-zero
- **Header Checksum Line:** `//CheckSum: 0x6E18`

## 2. Live Closed-Loop `Config(Pack(Route(D))) ≈ Route(D)` Check (`hcpu_controller` on `GW2A-18C`)

- **Verdict:** `PASS`
- **Routed vs Unpacked Logic LUTs:** `7` routed -> `7` unpacked (exact match)
- **Routed vs Unpacked Output Pins (OBUF):** `6` routed -> `6` unpacked (exact match)
- **Routed vs Unpacked DFFCE:** `1` routed -> `2` unpacked
- **Negative Control (1-bit frame flip in `.fs`):** `PASS` (`gowin_unpack_rejected_crc_or_frame`)

## 3. Full-Chip `hcpu_gowin_top` Apicula `gowin_unpack` Consistency Check (**NOT Formal Equivalence**)

- **Epistemic Classification:** `CONFIGURATION_UNPACK_CONSISTENCY_CHECK_NOT_FORMAL_EQUIVALENCE (DP / CC)` — **this full-chip unpack check is a configuration consistency audit, NOT a formal equivalence proof**.
- **Fresh Full-Chip Bitstream SHA-256:** `60b92b115f9b68342ee7d2fc8059b2688f62497ece761ab63c585ae05dc03088` (`7,261,512` bytes; differs from archived `loader_ret_fixed.fs` `b1d257dc…` due to different `nextpnr` placement trajectory: 31.47 MHz vs 30.83 MHz).
- **Unpacked Full-Chip Verilog:** `1,197,802` lines (`sha256=7c4f034d1f6c5ee4bf0d828fef5a238dec682332ebdb7c61cfba2fc751c01c8d`).
- **Key Unpacked Primitives:** `BSRAM=18` (matches 18 routed BSRAMs), `RAM16SDP4=6` (matches 6 routed RAM16SDP4s), `LUT4=18316`, `LUT2=1237`, `ALU=825`, `MUX2=20720`, `OBUF=8`, `IOBUF=5`.
- **Full-Chip Negative Control (1-bit frame flip at line 100):** `PASS (rejected by gowin_unpack CRC assertion)`.
- **Open Formal Obligation:** Formal netlist equivalence between the `1,197,802`-line unpacked Verilog and `route.json` remains OPEN.

## 4. Lean 3.51.1 Configuration Model

- Formalized in `formal/bitstream/ConfigurationModel.lean` (`0 sorry`, `0 admit`), explicitly separating SHA-256 integrity from semantic configuration equivalence.
