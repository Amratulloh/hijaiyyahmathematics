# Phase P6 — Independent Post-Route Static Timing Analysis Report

- **Generated (UTC):** `2026-12-24T15:41:20.149355+00:00`
- **Target Device:** `GW2AR-LV18QN88C8/I7` (Sipeed Tang Nano 20K)
- **Source Timing JSON:** `evidence/ret/after/fpga_build/timing.json` (`sha256:44a31863e0dfe5e0...`)
- **Target Frequency:** `27.0 MHz` (`37.0370 ns`)
- **Reported Fmax:** `30.83 MHz` (nextpnr) / `30.83 MHz` (independent path sum)
- **Log vs JSON Agreement:** `True`
- **Timing Closure Status:** `PASS`
- **Negative Control (+10 ns delay injection):** `PASS (violation caught)`

> **Scientific Note:** Timing closure is checked **separately** from logical/functional equivalence. This timing measurement applies ONLY to the exact source/bitstream revision referenced above and is NOT carried forward to modified RTL without a fresh build.

## Critical Path Breakdown (Recomputed Independently)

| Path | Segments | Logic (ns) | Routing (ns) | Total (ns) | Slack @ 27 MHz (ns) | Fmax (MHz) |
|---:|---:|---:|---:|---:|---:|---:|
| #0 | 95 | 15.305 | 17.095 | 32.435 | +4.602 | 30.83 |

## Device Utilization (`timing.log`)

| Primitive | Used | Available | % |
|---|---:|---:|---:|
| `VCC` | 1 | 1 | 100% |
| `IOB` | 11 | 66 | 16% |
| `LUT4` | 15885 | 20736 | 76% |
| `IOLOGICI` | 0 | 384 | 0% |
| `IOLOGICO` | 0 | 384 | 0% |
| `MUX2_LUT5` | 1980 | 10368 | 19% |
| `MUX2_LUT6` | 285 | 5184 | 5% |
| `MUX2_LUT7` | 119 | 2592 | 4% |
| `MUX2_LUT8` | 30 | 2592 | 1% |
| `ALU` | 2062 | 15552 | 13% |
| `GND` | 1 | 1 | 100% |
| `DFF` | 5129 | 15552 | 32% |
| `RAM16SDP4` | 6 | 648 | 0% |
| `BSRAM` | 18 | 46 | 39% |
| `ALU54D` | 0 | 24 | 0% |
| `MULTADDALU18X18` | 0 | 24 | 0% |
| `MULTALU18X18` | 0 | 24 | 0% |
| `MULTALU36X18` | 0 | 24 | 0% |
| `MULT36X36` | 0 | 12 | 0% |
| `MULT18X18` | 0 | 48 | 0% |
| `MULT9X9` | 0 | 96 | 0% |
| `PADD18` | 0 | 48 | 0% |
| `PADD9` | 0 | 96 | 0% |
| `GSR` | 1 | 1 | 100% |
| `OSC` | 0 | 1 | 0% |
| `rPLL` | 0 | 2 | 0% |
| `GW_JTAG` | 0 | 1 | 0% |
| `BUFG` | 1 | 24 | 4% |
| `DQCE` | 0 | 24 | 0% |
| `DCS` | 0 | 8 | 0% |
| `DHCEN` | 0 | 24 | 0% |
| `CLKDIV` | 0 | 8 | 0% |
| `CLKDIV2` | 0 | 16 | 0% |
