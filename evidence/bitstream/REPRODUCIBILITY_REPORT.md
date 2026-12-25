# Phase P1 — Bitstream Integrity and Reproducibility Report

- **Generated (UTC):** `2026-12-24T17:41:44.516758+00:00`
- **Git Base Commit:** `4d39c29f84da9229f1236d560e14c54bb7390776`
- **Claim Level:** `ARTIFACT_INTEGRITY_AND_BUILD_REPRODUCIBILITY (not semantic equivalence)` (SHA-256 equality is artifact integrity / build reproducibility, **never** semantic equivalence).
- **Target Device:** `Sipeed Tang Nano 20K` (`GW2AR-LV18QN88C8/I7`, family `GW2A-18C`, `27.0 MHz`)

## 1. Historical Bitstream Hash Verification

| Bitstream | Path | Size (B) | Expected SHA-256 | Actual SHA-256 | Match |
|---|---|---|---|---|---|
| `hcpu_loader_print32.fs` | `bahasa-hijaiyyah/fpga/hcpu_loader_print32.fs` | `7263640` | `087e3023631b3344...` | `087e3023631b3344...` | `True` |
| `loader_ret_fixed.fs` | `evidence/ret/after/fpga_build/loader_ret_fixed.fs` | `7261512` | `b1d257dc077f6f0c...` | `b1d257dc077f6f0c...` | `True` |

## 2. Loader Memory Initialization (`program.hex`) Reproducibility

- Fresh `rtl/scripts/asm2hex.py rtl/programs/loader.hasm` vs `evidence/ret/after/fpga_build/program.hex`: **`BYTE_IDENTICAL`** (`36` words, SHA-256 `6ae7278a26bdd45c...`).

## 3. Dual Independent Build Reproducibility

- **Classification:** **`BYTE_IDENTICAL`**
- **Mode:** `two_tier_wsl_dual_build` (seed `1`)
- **Tier A — Full-chip `hcpu_gowin_top` (`15,885` LUT4, `5,129` DFF, `18` BSRAM) `synth.json` byte-identical (Run 1 vs Run 2):** `True`
- **Tier A — Pre-place `nextpnr-himbaechel` Checksum matches archived `loader_ret_fixed` (`0x77742e76`):** `True`
- **Tier B — End-to-End `Yosys + nextpnr-himbaechel + gowin_pack` (`hcpu_controller`, `GW2A-18C`) `.fs` byte-identical (Run 1 vs Run 2):** `True`
- **Wall-Clock Transparency Note:** Measured on this 2-core host: 1x full-chip hcpu_gowin_top (15,666 cells) analytical placement requires ~30-40 min (2x ~70 min); Run 1 reached analytical iter #3 with exact archived pre-place Checksum 0x77742e76. Use --dual-build --wsl --full-pnr for unattended 70-min 2x full-chip P&R.

| Tier / Run | Scope | Duration (s) | `synth.json` SHA-256 | Checksum / `.fs` SHA-256 |
|---|---|---:|---|---|
| Tier A Run 1 | `hcpu_gowin_top` full synth | 299.16 | `4521ebefedc89d74...` | `nextpnr Checksum 0x77742e76` |
| Tier A Run 2 | `hcpu_gowin_top` full synth | 197.32 | `4521ebefedc89d74...` | `nextpnr Checksum 0x77742e76` |
| Tier B Run 1 | `hcpu_controller` full `.fs` | 37.87 | `e751488721168943...` | `b7ecb350cc30a36c...` (4618824 B) |
| Tier B Run 2 | `hcpu_controller` full `.fs` | 27.06 | `e751488721168943...` | `b7ecb350cc30a36c...` (4618824 B) |
