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

**[Run locally](#run-locally) · [Modules](#whats-inside) · [Architecture](#architecture) · [Verification](#verification-status) · [Repository layout](#repository-layout) · [Credits](#credits)**

</div>

<img src=".github/assets/divider.svg" width="100%" alt="">

**HOM · Hijaiyyah Operating Machine** is an English desktop application for exploring the 28 canonical letters, their 18-component vectors and the LISAN programming language.

![Interactive Exomatrix view with 28 Hijaiyyah letters](docs/exomatrix.png)

<div align="center">

| 28 | 18 | 17 | 11 | 16 |
| :---: | :---: | :---: | :---: | :---: |
| canonical letters | components per vector | modules with a 3D guide | opcodes checked before and after Gowin mapping | local release checks |

</div>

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

**From letterforms to Hybit computing.** [This guide](docs/FROM_LETTERS_TO_HYBIT.md) follows two letters, Jim and Kha, through shape, math, Hybit, program and hardware. Each stage links to its code, evidence and test results.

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
| Synthesized netlist | RTL equivalent to the Gowin-mapped netlist for 19 of the 21 modules tried ([report](evidence/synthesis/EQUIVALENCE_REPORT.md)). `hcpu_mul`, `hcpu_mmio`, `hcpu_execute`, `hcpu_memory`, `hcpu_codex_alu`, `hcpu_regfile`, `hcpu_dataram` and the complete `hcpu_top` remain open | ![partial](https://img.shields.io/badge/-partial-e4b23a?style=flat-square) |
| `RET` (`0x2F`) / `CALL` (`0x2E`) fault squash | Lean 3 (`P1`–`P10`), SymbiYosys k-induction & BMC + negative control, `10,000` SW / `1,000` RTL differential, and `73/73` physical Tang Nano 20K runs ([`HCPU-RET-Verification-Evidence.zip`](evidence/ret/HCPU-RET-Verification-Evidence.zip)) | ![verified](https://img.shields.io/badge/-scoped_verified-3ee08a?style=flat-square) |
| Full compiler | Tested: evaluator, HVM, RTL simulation and board gave the same output for 19 LISAN programs ([results](bahasa-hijaiyyah/hasil/data/programs.csv)). Z3 checks cover literals, memory regions, arithmetic, comparisons and the branches of `if`, `while` and `for`, and 16 compiled programs were validated one by one ([report](evidence/compiler/FULL_COMPILER_REPORT.md)). **No proof** for the whole language | ![tested](https://img.shields.io/badge/-tested,_not_proved-e4b23a?style=flat-square) |
| HPG1 container | Z3 and Lean 3: any change to one word changes the checksum, and relocation leaves opcode and register fields intact ([report](evidence/compiler/HPG1_VERIFICATION_REPORT.md)). The additive checksum does not detect swapped words; SHA-256 does. The builder and the SD-card pre-scan in `rtl/hcpu_sdio.v` still disagree on 3 opcodes: `HALT`, `PUSH` and `POP` | ![partial](https://img.shields.io/badge/-partial-e4b23a?style=flat-square) |
| Routed design | Static timing after routing: 30.83 MHz for a 27 MHz target ([report](evidence/ret/RET_FPGA_REPORT.md)). Equivalence was proved for one module, `hcpu_controller` ([report](evidence/routing/ROUTED_EQUIVALENCE_REPORT.md)). **No equivalence proof** for the complete design | ![timing](https://img.shields.io/badge/-timing_met,_not_proved-e4b23a?style=flat-square) |
| Bitstream | Identified by SHA-256: `087e3023…` before the `RET` fix, `b1d257dc…` after it ([report](evidence/ret/RET_FPGA_REPORT.md)). Synthesis of the full chip was repeated with an identical netlist ([report](evidence/bitstream/REPRODUCIBILITY_REPORT.md)). **No equivalence proof** between the design and the bitstream | ![open](https://img.shields.io/badge/-open-8a99a6?style=flat-square) |
| Physical board | Tang Nano 20K: 19 LISAN programs matched on the bitstream before the `RET` fix; 73 of 73 runs of 10 test cases matched on the one after it. A later suite of 28 programs ran 14 of them on the board, 12 in H-ISA and 2 in LISAN, and all 14 matched; the other 14 were compared in software only ([report](evidence/physical_board/BOARD_REPORT.md)). Tests cover only these programs | ![tested](https://img.shields.io/badge/-tested,_not_proved-e4b23a?style=flat-square) |

> [!NOTE]
> The hardware proofs and the later board suite used the HCPU source **with** the `RET` fault fix. The files in [`rtl/`](rtl) still hold the version before that fix, so these hardware proofs do not apply to them unchanged.

All 32 Lean files in [`formal/`](formal) pass in Lean 3.51.1 without `sorry` or `admit` ([results](evidence/end_to_end/LEAN_CHECK_RESULTS.json)).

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
| [`docs/`](docs) | Technical guide, runnable example and images |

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
