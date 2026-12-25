# From letterforms to Hybit computing

This page is the technical companion to the [Purpose section of the website](https://www.hijaiyyahmathematic.tech/#purpose). It follows the letters Jim (ج) and Kha (خ) through five stages and links each stage to its code, evidence and test results.

**Goal.** Build a computing model that other laboratories can reproduce, test on hardware and extend independently.

Hybit stands for *Hijaiyyah Hyperdimensional Bit Integration Technology*. A Hybit stores the geometric classes of a letter in an ordered set of fields, so that a program can operate on the structure of the letter. It is a mathematical and programming model that runs on binary hardware.

| Stage | Result for Jim and Kha | Verification |
| --- | --- | --- |
| [1. Shape](#1-shape) | Same body, different dot position | Dataset sealed by checksum and signature |
| [2. Math](#2-math) | Squared distance 2 | Recomputed by the example script |
| [3. Hybit](#3-hybit) | One 72-bit record per letter | Packing and guards checked by the script |
| [4. Program](#4-program) | `HDOT` gives 12 and 11 | Software machine and simulated processor agree |
| [5. Hardware](#5-hardware) | This example was not run on a board | Other programs were tested on a Tang Nano 20K |

## Reproduce the example

```bash
python docs/examples/jim_kha.py          # stages 1 to 4, standard Python only
python docs/examples/jim_kha.py --rtl    # also simulates the HCPU, needs Icarus Verilog
```

[`jim_kha.py`](examples/jim_kha.py) recomputes every value below and stops with an error if one differs.

## 1. Shape

Jim and Kha share the same main curve and accompanying line. Jim carries its dot inside the body, Kha above it. Counting one dot for each letter would lose that difference, so the dots are recorded by position: above, inside, below.

```text
Jim  (Na, Nb, Nd) = (0, 1, 0)
Kha  (Na, Nb, Nd) = (1, 0, 0)
```

| | Links |
| --- | --- |
| Code | [`codex_entry.py`](../src/hijaiyyah/core/codex_entry.py) names the fields; [`mainpath.py`](../src/hijaiyyah/skeleton/mainpath.py) and [`csgi.py`](../src/hijaiyyah/skeleton/csgi.py) model the skeleton and its main path |
| Data | [`hm28.csv`](../data/hm28.csv), [`hm28.json`](../data/hm28.json) and the [reference glyphs](../data/kfgqpc/glyphs) |
| Evidence | [Release manifest](../release/HL-18E-v1.0/MANIFEST.json), [certificate](../release/HL-18E-v1.0/CERTIFICATE.json) and [signature](../release/HL-18E-v1.0/RELEASE_SEAL.txt.sig) |
| Limit | The seal shows that the table is unchanged. It does not show that independent observers would classify every glyph the same way |

## 2. Math

Moving one dot changes two coordinates. The distance records the change even though both letters have one dot.

```text
N(Jim) − N(Kha) = (−1, 1, 0)
d² = (−1)² + 1² + 0² = 2
```

| | Links |
| --- | --- |
| Code | [`vektronometry.py`](../src/hijaiyyah/algebra/vektronometry.py) for norms, inner products and angles; [`normivektor.py`](../src/hijaiyyah/algebra/normivektor.py) for differences and distances |
| Tests | Stage 2 of [`jim_kha.py`](examples/jim_kha.py) |
| Limit | The script checks this pair. It is not a proof about other alphabets or glyph styles |

## 3. Hybit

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
| Code | [`rom.py`](../src/hijaiyyah/core/rom.py) packs the 72-bit form; [`hybit.py`](../src/hijaiyyah/core/hybit.py) defines the unit; [`guards.py`](../src/hijaiyyah/core/guards.py) checks validity |
| Hardware form | [`hcpu_rom.v`](../rtl/hcpu_rom.v) and [`hcpu_guard.v`](../rtl/hcpu_guard.v) |
| Tests | Stage 3 of [`jim_kha.py`](examples/jim_kha.py): packing, unpacking and guards |

### Bits, qubits and Hybit

| | Bit | Qubit | Hybit |
| --- | --- | --- | --- |
| Representation | Binary digit | Quantum state | Structured geometric record |
| Space | {0, 1} | Hilbert space | 𝒱 ⊆ ℕ₀¹⁸ |
| Operations | Boolean logic | Quantum operations | Codex algebra |
| Implementation | Digital circuits | Quantum devices | Digital registers and logic |

These units describe different levels of a system. Hybit does not replace the bit. Whether it forms a distinct computing paradigm needs formal results and comparisons on equivalent tasks, which are not available yet.

## 4. Program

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
| Assembler and machine | [`assembler.py`](../src/hijaiyyah/hisa/assembler.py), [`opcodes.py`](../src/hijaiyyah/hisa/opcodes.py), [`machine.py`](../src/hijaiyyah/hisa/machine.py) |
| LISAN language | [Compiler](../src/hijaiyyah/lisan/compiler.py) and [16 example programs](../bahasa-hijaiyyah/examples), including [Codex operations](../bahasa-hijaiyyah/examples/13_codex_ops.hij) |
| Evidence | [Assembler](../evidence/assembler/ASSEMBLER_PROOF_REPORT.md), [compiler](../evidence/compiler/FULL_COMPILER_REPORT.md) and [HPG1 container](../evidence/compiler/HPG1_VERIFICATION_REPORT.md) reports |
| Abstract theorem | [`Simulation.lean`](../bahasa-hijaiyyah/hasil/formal/Simulation.lean): the abstract interpreter simulates every well-formed two-counter program. Its counters are unbounded; the machine uses 32-bit words |
| Test results | [19 LISAN programs](../bahasa-hijaiyyah/hasil/data/programs.csv) compared across the evaluator, the virtual machine, RTL simulation and the board |
| Limit | There is no proof that the compiler is correct for every LISAN program |

## 5. Hardware

The path to hardware is `H-ISA → HVM / HCPU` and `RTL → FPGA`. With `--rtl`, the example runs on the simulated HCPU and gives the same 12 and 11.

**This Jim and Kha example has not been run on a physical board.** The board results below come from other programs.

| Test on the Tang Nano 20K | Result | Links |
| --- | --- | --- |
| Return behaviour of the processor (`RET`, `CALL`) | 73 of 73 runs matched, 10 test cases | [Report](../evidence/ret/RET_FPGA_REPORT.md), [archive](../evidence/ret/HCPU-RET-Verification-Evidence.zip) |
| H-ISA and LISAN programs, including one that uses all 28 letters | 14 of 14 programs matched | [Report](../evidence/physical_board/BOARD_REPORT.md), [results](../evidence/physical_board/RESULTS.json) |
| LISAN programs on the earlier bitstream | 19 of 19 programs matched | [Results](../bahasa-hijaiyyah/hasil/data/programs.csv) |

| | Links |
| --- | --- |
| Code | [`hcpu_top.v`](../rtl/hcpu_top.v), the [Codex arithmetic unit](../rtl/hcpu_codex_alu.v) and the [RTL testbench](../rtl/tb/tb_parity.v) |
| Formal evidence | [Single instructions](../evidence/hcpu/OPCODE_VERIFICATION_REPORT.md), [pipeline](../evidence/hcpu/PIPELINE_PROOF_REPORT.md), [synthesis](../evidence/synthesis/EQUIVALENCE_REPORT.md), [routing](../evidence/routing/ROUTED_EQUIVALENCE_REPORT.md) and [bitstream](../evidence/bitstream/REPRODUCIBILITY_REPORT.md) |
| Limit | Board runs are tests of the chosen programs. The files in [`rtl/`](../rtl) predate the `RET` fault fix used for the first two board tests |

## Technologies in this model

| Technology | Role | In this repository |
| --- | --- | --- |
| HOM | Interactive laboratory for Hijaiyyah Mathematics | [`hom-gui-en/`](../hom-gui-en) |
| Hybit | Structured information unit for Codex operations | [`core/`](../src/hijaiyyah/core) |
| LISAN | Programming language using Hijaiyyah letters | [`lisan/`](../src/hijaiyyah/lisan) |
| H-ISA | Instruction set for scalar and Codex operations | [`hisa/`](../src/hijaiyyah/hisa) |
| HVM | Virtual machine for executing programs | [`vm/`](../src/hijaiyyah/vm) |
| HCPU | Processor architecture with a Codex arithmetic unit | [`rtl/`](../rtl) |
| HPG1 | Program container with a checksum and relocation checks | [`build_container.py`](../rtl/scripts/build_container.py), [report](../evidence/compiler/HPG1_VERIFICATION_REPORT.md) |
| HM28 | Reference table of the 28 letters, sealed by checksum and digital signature | [`data/`](../data), [release](../release/HL-18E-v1.0) |
| Tang Nano 20K | FPGA board for physical tests: 73 return-behaviour runs and 14 programs matched | [`RET` report](../evidence/ret/RET_FPGA_REPORT.md), [board report](../evidence/physical_board/BOARD_REPORT.md) |
| NUI, HCI | Described on the [website](https://www.hijaiyyahmathematic.tech/#purpose) | Not included |

## What must still be demonstrated

| Question | Current state |
| --- | --- |
| **Geometry.** Do independent observers recover the same classes and turning levels from the reference glyphs? | Open. No independent study is included here |
| **Mathematics.** Which operations preserve the constraints of a valid Codex? | Guards are implemented and checked; see [`guards.py`](../src/hijaiyyah/core/guards.py) |
| **Computation.** What does the two-counter theorem establish, and where do finite limits apply? | Proved for the abstract model; 32-bit limits stated in the [verification guide](../formal/README.md) |
| **Hardware.** Do instructions, register transfers and physical outputs agree with the reference model? | Partial; see the [open obligations](../evidence/end_to_end/OPEN_OBLIGATIONS.md) |
| **Independent development.** Can another group implement the specification and reproduce the results? | Open. No independent reproduction is recorded here |

The [verification table](../README.md#verification-status) gives the status of each layer.
