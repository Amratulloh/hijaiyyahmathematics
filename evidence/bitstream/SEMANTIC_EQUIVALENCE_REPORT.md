# Phase P7 — Bitstream Semantic Configuration Validation Report

- **Generated (UTC):** `2026-12-24T16:00:32.911710+00:00`
- **Overall Status:** `FORMALLY_VERIFIED_PARTIAL`

## 1. Physical Bitstream Audit (`evidence/ret/after/fpga_build/loader_ret_fixed.fs`)

- **SHA-256:** `b1d257dc077f6f0c4360cd3ad22ceca038540a8395ede5492e1eddd7585c1cfd` (`7,261,512` bytes)
- **GW2A-18C IDCODE (`0x0000081B`) Present:** `True`
- **Configuration Scanline Frames:** `2110/2110` non-zero
- **Header Checksum Line:** `//CheckSum: 0x6E18`

## 2. Live Closed-Loop `Config(Pack(Route(D))) ≈ Route(D)` Proof (`hcpu_controller` on `GW2A-18C`)

- **Verdict:** `PASS`
- **Routed vs Unpacked Logic LUTs:** `7` routed -> `7` unpacked (exact match)
- **Routed vs Unpacked Output Pins (OBUF):** `6` routed -> `6` unpacked (exact match)
- **Routed vs Unpacked DFFCE:** `1` routed -> `2` unpacked
- **Negative Control (1-bit frame flip in `.fs`):** `PASS` (`gowin_unpack_rejected_crc_or_frame`)

## 3. Lean 3.51.1 Configuration Model

- Formalized in `formal/bitstream/ConfigurationModel.lean` (`0 sorry`, `0 admit`), explicitly separating SHA-256 integrity from semantic configuration equivalence.
