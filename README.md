<div align="center">

<img src=".github/assets/hero.svg" width="100%" alt="HOM, Hijaiyyah Operating Machine: 28 Hijaiyyah letters on a glowing board">
<img src=".github/assets/question.svg" width="100%" alt="How does the geometric structure of the 28 Hijaiyyah letters of the ‘Uthmānī rasm become formal mathematics and a technological architecture?">

<br>

<img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=062014" alt="Python 3.11+">
<img src="https://img.shields.io/badge/GUI-Tk_desktop-3ee08a?style=for-the-badge&labelColor=062014" alt="Tk desktop">
<img src="https://img.shields.io/badge/RTL-Verilog-3ee08a?style=for-the-badge&labelColor=062014" alt="Verilog RTL">
<img src="https://img.shields.io/badge/proofs-Lean_3_·_Z3_·_Yosys-3ee08a?style=for-the-badge&labelColor=062014" alt="Lean 3, Z3, Yosys">
<br>
<img src="https://img.shields.io/badge/verification-partial-e4b23a?style=for-the-badge&labelColor=062014" alt="Verification: partial">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-proprietary-e4b23a?style=for-the-badge&labelColor=062014" alt="License: proprietary"></a>
<a href="https://www.hijaiyyahmathematic.tech"><img src="https://img.shields.io/badge/website-hijaiyyahmathematic.tech-3ee08a?style=for-the-badge&labelColor=062014" alt="Website: hijaiyyahmathematic.tech"></a>

**[Letterforms to Hybit](#from-letterforms-to-hybit-computing) · [Run locally](#run-locally) · [Modules](#whats-inside) · [Architecture](#architecture) · [Verification](#verification-status) · [Repository layout](#repository-layout) · [Credits](#credits)**

</div>

<img src=".github/assets/divider.svg" width="100%" alt="">

**HOM · Hijaiyyah Operating Machine** is an English desktop application for exploring the 28 canonical letters, their 18-component vectors and the LISAN programming language.

![Interactive Exomatrix view with 28 Hijaiyyah letters](docs/exomatrix.png)

<div align="center">

| 28 | 18 | 17 | 11 | 16 |
| :---: | :---: | :---: | :---: | :---: |
| canonical letters | components per vector | modules with a 3D guide | opcodes checked before and after Gowin mapping | local release checks |

</div>

## From letterforms to Hybit computing

Two letters, Jim (ج) and Kha (خ), followed through five stages. Each stage lists its code, evidence, test results and limits.

**Goal.** Build a computing model that other laboratories can reproduce, test on hardware and extend independently.

Hybit stands for *Hijaiyyah Hyperdimensional Bit Integration Technology*. A Hybit stores the geometric classes of a letter in an ordered set of fields, so that a program can operate on the structure of the letter. It is a mathematical and programming model that runs on binary hardware.

| Stage | Result for Jim and Kha | Verification |
| --- | --- | --- |
| [1. Shape](#1-shape) | Same body, different dot position | Dataset sealed by checksum and signature |
| [2. Math](#2-math) | Squared distance 2 | Recomputed by the example script |
| [3. Hybit](#3-hybit) | One 72-bit record per letter | Packing and guards checked by the script |
| [4. Program](#4-program) | `HDOT` gives 12 and 11 | Software machine and simulated processor agree |
| [5. Hardware](#5-hardware) | This example was not run on a board | Other programs were tested on a Tang Nano 20K |

[Technical guide](docs/hybit-computing.md) / [Journal supplement](supplements/foundations/README.md) / [Check all 28 records and 784 ordered products](docs/examples/hm28_conformance.py) / [Interactive website](https://www.hijaiyyahmathematic.tech/#purpose)

### Reproduce the example

```bash
python docs/examples/jim_kha.py          # stages 1 to 4, standard Python only
python docs/examples/jim_kha.py --rtl    # also simulates the HCPU, needs Icarus Verilog
```

[`jim_kha.py`](docs/examples/jim_kha.py) recomputes every value below and stops with an error if one differs.

### 1. Shape

Jim and Kha share the same main curve and accompanying line. Jim carries its dot inside the body, Kha above it. Counting one dot for each letter would lose that difference, so the dots are recorded by position: above, inside, below.

```text
Jim  (Na, Nb, Nd) = (0, 1, 0)
Kha  (Na, Nb, Nd) = (1, 0, 0)
```

| | Links |
| --- | --- |
| Code | [`codex_entry.py`](src/hijaiyyah/core/codex_entry.py) names the fields; [`mainpath.py`](src/hijaiyyah/skeleton/mainpath.py) and [`csgi.py`](src/hijaiyyah/skeleton/csgi.py) model the skeleton and its main path |
| Data | [`hm28.csv`](data/hm28.csv), [`hm28.json`](data/hm28.json) and the [reference glyphs](data/kfgqpc/glyphs) |
| Evidence | [Release manifest](release/HL-18E-v1.0/MANIFEST.json), [certificate](release/HL-18E-v1.0/CERTIFICATE.json) and [signature](release/HL-18E-v1.0/RELEASE_SEAL.txt.sig) |
| Limit | The seal shows that the table is unchanged. It does not show that independent observers would classify every glyph the same way |

### 2. Math

Moving one dot changes two coordinates. The distance records the change even though both letters have one dot.

```text
N(Jim) − N(Kha) = (−1, 1, 0)
d² = (−1)² + 1² + 0² = 2
```

| | Links |
| --- | --- |
| Code | [`vektronometry.py`](src/hijaiyyah/algebra/vektronometry.py) for norms, inner products and angles; [`normivektor.py`](src/hijaiyyah/algebra/normivektor.py) for differences and distances |
| Tests | Stage 2 of [`jim_kha.py`](docs/examples/jim_kha.py) |
| Limit | The script checks this pair. It is not a proof about other alphabets or glyph styles |

### 3. Hybit

A Hybit holds 18 fields: 14 core coordinates, three totals and a hamzah marker.

| Fields | Name | What is recorded |
| --- | --- | --- |
| Θ̂ | Inḥinā’ | Total absolute turning, rounded once to quarter turns |
| Na, Nb, Nd | Nuqṭah | Dots above, inside and below the body |
| Kp, Kx, Ks, Ka, Kc | Khaṭṭ | Main, curve-accompanying, upright at a loop, angled and loop-accompanying lines |
| Qp, Qx, Qs, Qa, Qc | Qaws | Main, additional, smooth, sharp-turning and closed curves |
| AN, AK, AQ | Totals | Dots, lines and curves by group |
| H* | Marker | The small hamzah in Kaf |

The turning budget `U = Qx + Qs + Qa + 4Qc` and the residual `ρ = Θ̂ − U` are derived from these fields and used as consistency checks.

In the release ROM format each field takes four bits, so a letter is a 72-bit record:

```text
Jim  30 10 01 00 01 00 00 11 10
Kha  31 00 01 00 01 00 00 11 10
```

The processor uses a wider form of the same record: eight bits per field, or 144 bits, so that sums of letters have room.

| | Links |
| --- | --- |
| Code | [`rom.py`](src/hijaiyyah/core/rom.py) packs the 72-bit form; [`hybit.py`](src/hijaiyyah/core/hybit.py) defines the unit; [`guards.py`](src/hijaiyyah/core/guards.py) checks validity |
| Hardware form | [`hcpu_rom.v`](rtl/hcpu_rom.v) and [`hcpu_guard.v`](rtl/hcpu_guard.v) |
| Tests | Stage 3 of [`jim_kha.py`](docs/examples/jim_kha.py): packing, unpacking and guards |

#### Bits, qubits and Hybit

| | Bit | Qubit | Hybit |
| --- | --- | --- | --- |
| Representation | Binary digit | Quantum state | Structured geometric record |
| Space | {0, 1} | Hilbert space | 𝒱 ⊆ ℕ₀¹⁸ |
| Operations | Boolean logic | Quantum operations | Codex algebra |
| Implementation | Digital circuits | Quantum devices | Digital registers and logic |

These units describe different levels of a system. Hybit does not replace the bit. Whether it forms a distinct computing paradigm needs formal results and comparisons on equivalent tasks, which are not available yet.

### 4. Program

In H-ISA a letter can be an instruction. Opcode `E4` adds Jim to register `H0`, and `E6` adds Kha. `HDOT` then takes the inner product with Jim over the 14 core coordinates.

```asm
L_JIM               ; opcode E4, H0 = H0 + Jim   (use L_KHA, opcode E6, for Kha)
HLOAD H1, 5         ; H1 = Jim, entry 5 of the Master Table
HDOT  R1, H0, H1    ; R1 = inner product
PRINT R1
HALT
```

```text
HDOT(Jim, Jim) = 12
HDOT(Kha, Jim) = 11
```

The dot inside the body adds one only in the first run.

| | Links |
| --- | --- |
| Assembler and machine | [`assembler.py`](src/hijaiyyah/hisa/assembler.py), [`opcodes.py`](src/hijaiyyah/hisa/opcodes.py), [`machine.py`](src/hijaiyyah/hisa/machine.py) |
| LISAN language | [Compiler](src/hijaiyyah/lisan/compiler.py) and [16 example programs](bahasa-hijaiyyah/examples), including [Codex operations](bahasa-hijaiyyah/examples/13_codex_ops.hij) |
| Evidence | [Assembler](evidence/assembler/ASSEMBLER_PROOF_REPORT.md), [compiler](evidence/compiler/FULL_COMPILER_REPORT.md) and [HPG1 container](evidence/compiler/HPG1_VERIFICATION_REPORT.md) reports |
| Abstract theorem | [`Simulation.lean`](bahasa-hijaiyyah/hasil/formal/Simulation.lean): the abstract interpreter simulates every well-formed two-counter program. Its counters are unbounded; the machine uses 32-bit words |
| Test results | [19 LISAN programs](bahasa-hijaiyyah/hasil/data/programs.csv) compared across the evaluator, the virtual machine, RTL simulation and the board |
| Limit | There is no proof that the compiler is correct for every LISAN program |

### 5. Hardware

The path to hardware is `H-ISA → HVM / HCPU` and `RTL → FPGA`. With `--rtl`, the example runs on the simulated HCPU and gives the same 12 and 11.

**This Jim and Kha example has not been run on a physical board.** The board results below come from other programs.

| Test on the Tang Nano 20K | Result | Links |
| --- | --- | --- |
| Return behaviour of the processor (`RET`, `CALL`) | 73 of 73 runs matched, 10 test cases | [Report](evidence/ret/RET_FPGA_REPORT.md), [archive](evidence/ret/HCPU-RET-Verification-Evidence.zip) |
| 12 H-ISA programs and all 16 LISAN examples, two of them using all 28 letters | 28 of 28 programs matched | [Report](evidence/physical_board/BOARD_REPORT.md), [results](evidence/physical_board/RESULTS.json) |
| LISAN programs on the earlier bitstream | 19 of 19 programs matched | [Results](bahasa-hijaiyyah/hasil/data/programs.csv) |

| | Links |
| --- | --- |
| Code | [`hcpu_top.v`](rtl/hcpu_top.v), the [Codex arithmetic unit](rtl/hcpu_codex_alu.v) and the [RTL testbench](rtl/tb/tb_parity.v) |
| Formal evidence | [Single instructions](evidence/hcpu/OPCODE_VERIFICATION_REPORT.md), [pipeline](evidence/hcpu/PIPELINE_PROOF_REPORT.md), [synthesis](evidence/synthesis/EQUIVALENCE_REPORT.md), [routing](evidence/routing/ROUTED_EQUIVALENCE_REPORT.md) and [bitstream](evidence/bitstream/REPRODUCIBILITY_REPORT.md) |
| Limit | Board runs are tests of the chosen programs. The files in [`rtl/`](rtl) predate the `RET` fault fix used for the first two board tests |

### Technologies in this model

| Technology | Role | In this repository |
| --- | --- | --- |
| HOM | Interactive laboratory for Hijaiyyah Mathematics | [`hom-gui-en/`](hom-gui-en) |
| Hybit | Structured information unit for Codex operations | [`core/`](src/hijaiyyah/core) |
| LISAN | Programming language using Hijaiyyah letters | [`lisan/`](src/hijaiyyah/lisan) |
| H-ISA | Instruction set for scalar and Codex operations | [`hisa/`](src/hijaiyyah/hisa) |
| HVM | Virtual machine for executing programs | [`vm/`](src/hijaiyyah/vm) |
| HCPU | Processor architecture with a Codex arithmetic unit | [`rtl/`](rtl) |
| HPG1 | Program container with a checksum and relocation checks | [`build_container.py`](rtl/scripts/build_container.py), [report](evidence/compiler/HPG1_VERIFICATION_REPORT.md) |
| HM28 | Reference table of the 28 letters, sealed by checksum and digital signature | [`data/`](data), [release](release/HL-18E-v1.0) |
| Tang Nano 20K | FPGA board for physical tests: 73 return-behaviour runs and 28 programs matched | [`RET` report](evidence/ret/RET_FPGA_REPORT.md), [board report](evidence/physical_board/BOARD_REPORT.md) |
| NUI, HCI | Described on the [website](https://www.hijaiyyahmathematic.tech/#purpose) | Not included |

### What must still be demonstrated

| Question | Current state |
| --- | --- |
| **Geometry.** Do independent observers recover the same classes and turning levels from the reference glyphs? | Open. No independent study is included here |
| **Mathematics.** Which operations preserve the constraints of a valid Codex? | Guards are implemented and checked; see [`guards.py`](src/hijaiyyah/core/guards.py) |
| **Computation.** What does the two-counter theorem establish, and where do finite limits apply? | Proved for the abstract model; 32-bit limits stated in the [verification guide](formal/README.md) |
| **Hardware.** Do instructions, register transfers and physical outputs agree with the reference model? | Partial; see the [open obligations](evidence/end_to_end/OPEN_OBLIGATIONS.md) |
| **Independent development.** Can another group implement the specification and reproduce the results? | Open. No independent reproduction is recorded here |

The [verification table](#verification-status) gives the status of each layer.

## Run locally

Use Python 3.11 or newer with Tk on a graphical desktop. From the repository root run

~~~sh
python -m pip install -r hom-gui-en/requirements.txt
python hom-gui-en/launch_hom_en.py --tour
~~~

On Windows, open [Launch-HOM.cmd](hom-gui-en/Launch-HOM.cmd) for the workbench, [Tour-HOM.cmd](hom-gui-en/Tour-HOM.cmd) for all 17 examples or [Exomatrix-3D.cmd](hom-gui-en/Exomatrix-3D.cmd) to explore energy by letter. Use F1 for the guide and Esc to return.

See the [complete operating instructions](hom-gui-en/README.md) for examples, optional RTL simulation and tests. This repository contains the desktop edition and its runtime data.

## What's inside

| Group | Modules |
| --- | --- |
| **Workspace** | Overview · Mathematical Audit · Letter Explorer · Master Table · Geometry Lab · Five Fields · String Integral · Formal Theorems |
| **Programming** | LISAN IDE · HC IDE · HISA Machine · Bytecode Explorer · .hcell / HPG1 |
| **System** | CSGI Skeleton · HISAB Protocol · Release & Diagnostics · Dataset Export |

Each module has a **Workbench** and a **3D Guide** (F1). **Tour all 17** walks through every example in sidebar order. **Ctrl+K** finds any module.

## Architecture

<img src=".github/assets/architecture.svg" width="100%" alt="Architecture: HM-28 Master Table, LISAN/HC source, compiler, HPG1 container, then HVM and HCPU RTL to the Gowin FPGA flow, with same-output checks between evaluator, HVM and RTL">

**Run · HVM** compares the evaluator with the virtual machine and checks HPG1 outputs. **Run · RTL** adds a third result from Verilog simulation in Icarus. A disagreement shows **MISMATCH**.

### One codex, many media

<img src=".github/assets/hci-codex-machine.jpg" width="100%" alt="Hijaiyyah Codex Intelligence (HCI) drawn as a rack machine. Seven modules, from bottom to top: Data, Exchange, Language, Machine, System, Security and sequence, and Intelligence codex. The base is Hijaiyyah Mathematics, Chapters I–III. One light conduit joins the base to all seven modules: 504 values, guards and results stay the same.">

**Hijaiyyah Codex Intelligence (HCI)** is the arrangement of seven groups of codices on Hijaiyyah Mathematics, Chapters I–III. Each must carry the same 504 values, guards and operation results.

<sub>Illustration of Figure IV.2 in <i>Hijaiyyah Mathematics, Volume I</i>. It maps the whole project; it is not a photograph of a device or a test result. Some components shown, such as Ka’bah, Jamrah, Hijrah and Portal 8888, are not part of this repository. For what has been checked here, see <a href="#verification-status">Verification status</a>.</sub>

## Verification status

[Proofs, assumptions and reproduction steps](formal/README.md) · [Recorded checks](formal/evidence.json)

The LISAN IDE includes a **Compiler & FPGA** panel. Verification is partial. The arithmetic model uses 32-bit words. Hardware proofs cover individual instructions and selected modules, not the complete processor. Full compiler and physical FPGA equivalence remain open; the [open obligations](evidence/end_to_end/OPEN_OBLIGATIONS.md) are listed.

| Layer | Evidence | Status |
| --- | --- | :---: |
| Abstract interpreter | Lean 3 theorem for well-formed two-counter programs | ![proved](https://img.shields.io/badge/-proved-3ee08a?style=flat-square) |
| Numeric boundary | Lean 3: natural addition equals unsigned hardware addition exactly below 2³² | ![proved](https://img.shields.io/badge/-proved-3ee08a?style=flat-square) |
| Arithmetic compiler model | Lean 3: expression trees of constants, addition and subtraction, with a PRINT trace | ![proved](https://img.shields.io/badge/-proved-3ee08a?style=flat-square) |
| Literal emitter | Z3 over all 32-bit inputs on seven emitter paths | ![checked](https://img.shields.io/badge/-checked-3ee08a?style=flat-square) |
| Individual compilations | Independent parser, evaluator, HVM and optional RTL comparisons | ![per program](https://img.shields.io/badge/-per_program-e4b23a?style=flat-square) |
| H-ISA assembler | Z3 over all 32-bit instruction words, plus 134,322 round trips through the Python assembler ([report](evidence/assembler/ASSEMBLER_PROOF_REPORT.md)) | ![checked](https://img.shields.io/badge/-checked-3ee08a?style=flat-square) |
| RTL and synthesis | Two SAT obligations for 11 opcodes on a constrained two-stage datapath | ![checked](https://img.shields.io/badge/-checked-3ee08a?style=flat-square) |
| Single instructions in RTL | Bounded proof for all 84 opcodes implemented in hardware, through decode and execute, with symbolic operands and without stalls or flushes ([report](evidence/hcpu/OPCODE_VERIFICATION_REPORT.md)) | ![bounded proof](https://img.shields.io/badge/-bounded_proof-3ee08a?style=flat-square) |
| Pipeline | Induction proofs for forwarding, hazard control and the coupled fetch and trap units ([report](evidence/hcpu/PIPELINE_PROOF_REPORT.md)). **No proof** of the complete pipeline | ![partial](https://img.shields.io/badge/-partial-e4b23a?style=flat-square) |
| Synthesized netlist | RTL equivalent to the Gowin netlist, unit by unit, for 19 of the 24 units tried with the synthesis options of the board build, and for 21 of 24 with a restricted set of options ([report](evidence/synthesis/EQUIVALENCE_REPORT.md)). With the board options, `hcpu_codex_alu`, `hcpu_mul`, `hcpu_mmio`, `hcpu_font_rom` and `hcpu_layout_rom` remain open. `hcpu_execute`, `hcpu_memory`, `hcpu_dataram`, `hcpu_text_ram`, `hcpu_sdio` and the complete `hcpu_top` have no proof either | ![partial](https://img.shields.io/badge/-partial-e4b23a?style=flat-square) |
| `RET` (`0x2F`) / `CALL` (`0x2E`) fault squash | Lean 3 (`P1`–`P10`), SymbiYosys k-induction & BMC + negative control, `10,000` SW / `1,000` RTL differential, and `73/73` physical Tang Nano 20K runs ([`HCPU-RET-Verification-Evidence.zip`](evidence/ret/HCPU-RET-Verification-Evidence.zip)) | ![verified](https://img.shields.io/badge/-scoped_verified-3ee08a?style=flat-square) |
| Full compiler | Tested: evaluator, HVM, RTL simulation and board gave the same output for 19 LISAN programs ([results](bahasa-hijaiyyah/hasil/data/programs.csv)). Z3 checks cover literals, memory regions, arithmetic, comparisons and the branches of `if`, `while` and `for`, and 16 compiled programs were validated one by one ([report](evidence/compiler/FULL_COMPILER_REPORT.md)). **No proof** for the whole language | ![tested](https://img.shields.io/badge/-tested,_not_proved-e4b23a?style=flat-square) |
| HPG1 container | Z3 and Lean 3: any change to one word changes the checksum, and relocation leaves opcode and register fields intact ([report](evidence/compiler/HPG1_VERIFICATION_REPORT.md)). The additive checksum does not detect swapped words; SHA-256 does. The builder and the SD-card pre-scan in `rtl/hcpu_sdio.v` still disagree on 3 opcodes: `HALT`, `PUSH` and `POP` | ![partial](https://img.shields.io/badge/-partial-e4b23a?style=flat-square) |
| Routed design | Static timing after routing: 30.83 MHz for a 27 MHz target ([report](evidence/ret/RET_FPGA_REPORT.md)). Equivalence was proved for one module, `hcpu_controller` ([report](evidence/routing/ROUTED_EQUIVALENCE_REPORT.md)). In a fresh full-chip build, all 13,775 synthesized lookup tables kept their contents after routing; this is a consistency check. **No equivalence proof** for the complete design | ![timing](https://img.shields.io/badge/-timing_met,_not_proved-e4b23a?style=flat-square) |
| Bitstream | Identified by SHA-256: `087e3023…` before the `RET` fix, `b1d257dc…` after it ([report](evidence/ret/RET_FPGA_REPORT.md)). Synthesis of the full chip was repeated with an identical netlist ([report](evidence/bitstream/REPRODUCIBILITY_REPORT.md)). A fresh full-chip bitstream was unpacked again and its block-memory count matched; this is a consistency check, and that bitstream is not the one tested on the board. **No equivalence proof** between the design and the bitstream | ![open](https://img.shields.io/badge/-open-8a99a6?style=flat-square) |
| Physical board | Tang Nano 20K: 19 LISAN programs matched on the bitstream before the `RET` fix; 73 of 73 runs of 10 test cases matched on the one after it. A later suite ran 28 programs on the corrected bitstream, 12 in H-ISA and all 16 LISAN examples, and all 28 matched byte for byte, which makes 101 recorded runs with the fix ([report](evidence/physical_board/BOARD_REPORT.md)). Tests cover only these programs | ![tested](https://img.shields.io/badge/-tested,_not_proved-e4b23a?style=flat-square) |

> [!NOTE]
> The hardware proofs and the later board suite used the HCPU source **with** the `RET` fault fix. The files in [`rtl/`](rtl) still hold the version before that fix, so these hardware proofs do not apply to them unchanged.

All 33 Lean files in [`formal/`](formal) pass in Lean 3.51.1 without `sorry` or `admit`. For the Codex arithmetic unit they prove identities within one lane, not the sum over 14 lanes or the 14-cycle inner product ([results](evidence/end_to_end/LEAN_CHECK_RESULTS.json)).

<details>
<summary><b>What the Lean proofs do and do not cover</b></summary>

<br>

The Lean theorems cover the abstract models named above. They are not an extraction of the Python implementation, the compiler or the FPGA design. A successful program run covers only its chosen input. The remaining obligations are listed at the end of the [verification guide](formal/README.md).

</details>

## Repository layout

| Path | Contents |
| --- | --- |
| [`hom-gui-en/`](hom-gui-en) | The HOM English desktop, launchers and tests |
| [`src/hijaiyyah/`](src/hijaiyyah) | Core library: algebra, language, compiler, assembler, HISA, VM, integrity |
| [`data/`](data) | HM-28 dataset (JSON, CSV, manifest) and canonical glyph images |
| [`bahasa-hijaiyyah/`](bahasa-hijaiyyah) | LISAN examples, standard library and selected evidence |
| [`rtl/`](rtl) | HCPU Verilog sources and Gowin FPGA top level |
| [`formal/`](formal) | Lean 3 proofs, Z3 and Yosys checks, recorded evidence |
| [`evidence/`](evidence) | Verification reports by layer: assembler, compiler, HCPU, synthesis, routing, bitstream and board |
| [`evidence/ret/`](evidence/ret) | HCPU `RET` (`0x2F`) verification reports, checksums, and [`HCPU-RET-Verification-Evidence.zip`](evidence/ret/HCPU-RET-Verification-Evidence.zip) |
| [`release/HL-18E-v1.0/`](release/HL-18E-v1.0) | Master Table release: manifest, certificate, seal and Ed25519 signature |
| [`docs/`](docs) | Runnable example and images |

## Credits

| Role | Details |
| --- | --- |
| Author and designer | Maulana Amratulloh |
| Laboratory | Hijaiyyah Mathematical Computing Laboratory (HMCL) |
| Legal entity | [Amratulloh International Academy Foundation](https://akademihijaiyyahindonesia.com) |
| License | [Proprietary Software License](LICENSE) · All Rights Reserved |
| Website | [hijaiyyahmathematic.tech](https://www.hijaiyyahmathematic.tech) |
| Contact | [admin@akademihijaiyyahindonesia.com](mailto:admin@akademihijaiyyahindonesia.com) · [amratullohinternationalacademy@gmail.com](mailto:amratullohinternationalacademy@gmail.com) |

<img src=".github/assets/divider.svg" width="100%" alt="">

<div align="center">
<img src=".github/assets/foundation-seal.png" width="110" alt="Amratulloh International Academy Foundation seal">
&nbsp;&nbsp;
<img src=".github/assets/hmcl-stacked.png" width="110" alt="HMCL logo">
&nbsp;&nbsp;
<img src=".github/assets/hom-mark.png" width="90" alt="HOM mark">
<br><br>
<sub>© 2026 Hijaiyyah Mathematical Computing Laboratory (HMCL) · Amratulloh International Academy Foundation</sub>
</div>
