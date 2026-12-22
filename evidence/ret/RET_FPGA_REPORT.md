# Physical Tang Nano 20K FPGA Verification Report — `RET` (0x2F)

## 1. Hardware & Board Detection

Board and serial port were detected live (never assumed):

- **Board:** Sipeed Tang Nano 20K — Gowin `GW2A(R)-18(C)` (`GW2AR-LV18QN88C8/I7`)
- **JTAG Detection (`openFPGALoader --detect`):** `direct ft2232 interface`, JTAG `6.00 MHz`, `idcode 0x81b`, `manufacturer Gowin`, `family GW2A`, `model GW2A(R)-18(C)`, `irlength 8`
- **Serial UART Port:** `COM7` @ `115200` baud (8N1)
- **Programming Mode:** **Volatile SRAM ONLY** (`openFPGALoader -b tangnano20k -m <bitstream>`) — permanent SPI flash was **never** written.

---

## 2. Synthesis, Place & Route, and Static Timing Analysis (27 MHz Target)

Built cleanly from the post-fix production RTL (`rtl/hcpu_execute.v` + `rtl/hcpu_top.v` + `rtl/fpga/gowin/hcpu_gowin_top.v` + `rtl/programs/loader.hex` bootloader) in WSL2 OSS CAD Suite (`yosys 0.72+34` → `nextpnr-himbaechel 0.11.1 --router router2` → `gowin_pack`):

| Metric | Value | Limit / Target | Status |
|---|---|---|---|
| **Device** | `GW2AR-LV18QN88C8/I7` (`GW2A-18C`) | Tang Nano 20K | OK |
| **LUT4** | `15,885` / `20,736` (`76%`) | ≤ 100% | PASS |
| **DFF** | `5,129` / `15,552` (`32%`) | ≤ 100% | PASS |
| **ALU** | `2,062` / `15,552` (`13%`) | ≤ 100% | PASS |
| **BSRAM** | `18` / `46` (`39%`) | ≤ 100% | PASS |
| **RAM16SDP4** | `6` / `648` (`0%`) | ≤ 100% | PASS |
| **IOB** | `11` / `66` (`16%`) | ≤ 100% | PASS |
| **Post-Place Estimated Fmax** (`u_core.clk_27m`) | `31.43 MHz` | ≥ `27.00 MHz` | **PASS** |
| **Post-Route STA Fmax** (`u_core.clk_27m`) | **`30.83 MHz`** | ≥ **`27.00 MHz`** (`+3.83 MHz` margin) | **PASS** |
| **Router2 Runtime** | `194.67 s` (`HeAP Placer: 3532.06 s`) | — | OK |

### Bitstream Identity

| Bitstream | Size (bytes) | SHA-256 | Role |
|---|---|---|---|
| `bahasa-hijaiyyah/fpga/hcpu_loader_print32.fs` | `7,263,640` | `087e3023631b3344051222e3eff9e8bbf3c25235b15c835c7c479210a5a5f053` | **Pre-fix baseline** (reproduced `RET-002` printing `5\n`) |
| `evidence/ret/after/fpga_build/loader_ret_fixed.fs` | `7,261,512` | `b1d257dc077f6f0c4360cd3ad22ceca038540a8395ede5492e1eddd7585c1cfd` | **Post-fix production bitstream** (`ex_fault_halt` → `halt_squash`) |

Build logs are archived in `evidence/ret/after/fpga_build/` (`synth.log`, `timing.log`, `timing.json`, `pack.log`, `program.hex`, `loader_ret_fixed.fs`).

---

## 3. Physical Silicon Comparison: Before Fix vs. After Fix (`COM7`)

### A. Pre-Fix Baseline on Physical Tang Nano 20K (`evidence/ret/before/fpga_before.json`)

| Case | Expected UART | Observed Physical UART (Raw Hex) | Observed Text | Status |
|---|---|---|---|---|
| `RET-002` (`RET` kosong → `PRINT 5`) | Silent (`""`) | `350a0a4359434c45533d30313034364636300d0a0a` | **`5\n`** + `\nCYCLES=01046F60\r\n\n` | **FAIL (BUG REPRODUCED ON SILICON)** |
| `RET-011` (`PRINT 1234` → `RET` → `PRINT 5`) | `1234\n` | `313233340a350a0a4359434c45533d30323846304142460d0a0a` | **`1234\n5\n`** + `\nCYCLES=028F0ABF\r\n\n` | **FAIL (BUG REPRODUCED ON SILICON)** |
| `RET-026` (`HALT` → `PRINT 5`, control) | Silent (`""`) | `0a4359434c45533d30303441363833450d0a0a` | `""` + `\nCYCLES=004A683E\r\n\n` | PASS |

### B. Post-Fix Verification on Physical Tang Nano 20K (`evidence/ret/after/RET_FPGA_RESULTS.json`)

Every critical case was repeated **10×** (and supplementary boundary/fault cases 5× / 3×) with a fresh volatile SRAM load (`-m`) and fresh UART binary upload per run (**73/73 physical board runs PASS**):

| Case ID | Program Description | Repeats | Expected Program UART | Observed Physical Program UART (All Runs) | Sample Raw UART Capture Hex (Run #1, incl. `CYCLES` trailer) | Status |
|---|---|---:|---|---|---|---|
| **RET-002** | `MOVI R1,5 ; RET ; PRINT R1 ; HALT` (`HC-05`) | **10/10** | `""` (silent) | **`""` (silent)** | `0a4359434c45533d30303338383646420d0a0a` | **PASS** |
| **RET-011** | `PRINT 1234 ; MOVI R1,5 ; RET ; PRINT R1 ; HALT` (sentinel) | **10/10** | `1234\n` (`313233340a`) | **`1234\n` (`313233340a`)** | `313233340a0a4359434c45533d30303337443438450d0a0a` | **PASS** |
| **RET-026** | `MOVI R1,5 ; HALT ; PRINT R1` (regression control) | **10/10** | `""` (silent) | **`""` (silent)** | `0a4359434c45533d30303337334232410d0a0a` | **PASS** |
| **RET-012** | Valid `CALL` then `RET` → `PRINT 15` | **10/10** | `15\n` (`31350a`) | **`15\n` (`31350a`)** | `31350a0a4359434c45533d30303338394235460d0a0a` | **PASS** |
| **RET-013** | Nested `CALL` & `RET` (LIFO order) → `PRINT 1113` | **10/10** | `1113\n` (`313131330a`) | **`1113\n` (`313131330a`)** | `313131330a0a4359434c45533d30303339453135320d0a0a` | **PASS** |
| **RET-015** | Valid `RET` unwind to empty, then extra `RET` → `PRINT 9` | **5/5** | `3\n` (`330a`) | **`3\n` (`330a`)** | `330a0a4359434c45533d30303339414344350d0a0a` | **PASS** |
| **RET-016** | `CALL` to exact `RA_DEPTH=32`, full unwind → `PRINT 32` | **5/5** | `32\n` (`33320a`) | **`32\n` (`33320a`)** | `33320a0a4359434c45533d30303435463144430d0a0a` | **PASS** |
| **RET-017** | `CALL` overflow at depth 33 (`HC-04`) → `PRINT` | **5/5** | `""` (silent) | **`""` (silent)** | `0a4359434c45533d30303436433342410d0a0a` | **PASS** |
| **RET-032** | Invalid `HLOAD H0, 0` (`HC-01`) → `PRINT` | **5/5** | `""` (silent) | **`""` (silent)** | `0a4359434c45533d30303337414231380d0a0a` | **PASS** |
| **BSM-112** | Native `L_BA ; L_SIN ; L_MIM ; HNRM2 ; PRINT` | **3/3** | `112\n` (`3131320a`) | **`112\n` (`3131320a`)** | `3131320a0a4359434c45533d30303338353739460d0a0a` | **PASS** |
| **TOTAL** | **10 physical test cases** | **73/73** | — | **73/73 EXACT MATCH** | *(full 73 captures in `RET_FPGA_RESULTS.json`)* | **PASS** |

> **Observability Note (Epistemic Honesty):** The production `hcpu_gowin_top` UART loader exposes program UART output (`PRINT`/`EMITS`) and the `CYCLES=` hardware halt trailer (confirming `halted = 1` was reached on silicon). It does not expose a separate register/RAM dump port on the production bitstream; internal GPR, H-Reg, RAM, and `ra_sp` state equivalence is verified in lockstep on the identical Verilog RTL via Icarus Verilog (32 deterministic + 1,000 random + 34 depth sweep), Verilator 5.055 (18 cases), and SymbiYosys formal verification (`ret_inductive_prove.sby` + `ret_top_bmc.sby`). Note also that `CYCLES=` in the loader bitstream includes host-to-board UART program download time (~3.6M–4.6M cycles at 27 MHz ≈ 135–170 ms) plus program execution cycles.
