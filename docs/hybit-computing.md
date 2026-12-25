# From glyph classification to a running Hybit program

[Interactive introduction](https://www.hijaiyyahmathematic.tech/#purpose) / [Jim and Kha](examples/jim_kha.py) / [All 28 letters](examples/hm28_conformance.py) / [Verification status](../README.md#verification-status)

**Research question.** How does the geometric structure of the 28 Hijaiyyah letters of the ‘Uthmānī rasm become formal mathematics and a technological architecture?

The goal is to give another laboratory enough information to implement a compatible system and identify the first stage at which results disagree. A useful starting experiment changes only the position of a dot. Follow that change through the classification, memory layout, arithmetic and processor output.

Run from the project root with Python 3.11 or later. The first two commands use the standard library and this checkout. The third also needs Icarus Verilog and its vvp runtime.

~~~sh
python docs/examples/jim_kha.py
python docs/examples/hm28_conformance.py
python docs/examples/jim_kha.py --rtl
~~~

## 1. What the shape contributes

Use the [reference glyphs](../data/kfgqpc/glyphs) in HM28 order. A reproducible measurement needs the exact glyph, a [skeleton graph](../src/hijaiyyah/skeleton/csgi.py), a [main path](../src/hijaiyyah/skeleton/mainpath.py) and a classification record. Keep the input, intermediate graph, path, thresholds and any tie-breaking decisions. Both examples above start from the [released table](../data/hm28.csv). Repeating the classification independently from the outlines remains a separate experiment.

Inḥinā’ measures accumulated absolute turning along the path. If the angle $a$ is expressed in radians, use $Q_{90}(a)=\lfloor 2a/\pi+1/2\rfloor$. Round once after accumulation. Jim and Kha both have level 3. Its representative is $3\pi/2$ or 270°, and every angle from 225° inclusive to 315° exclusive rounds to this level. The stored value cannot select a unique angle within that interval.

| Fields in order | Classification | A distinction to preserve |
| --- | --- | --- |
| 1 | Quantised turning | Ha and Lam agree on the other core coordinates but turn by different amounts |
| 2–4 | Nuqṭah, above / inside / below | Jim has an interior dot. Kha has an upper dot |
| 5–9 | Khaṭṭ, main / accompanying a curve / upright at a loop / angled / accompanying a loop | Ba has a line accompanying a curve. Kaf has an angled line. Both line totals equal one |
| 10–14 | Qaws, main / additional / smooth / sharp turn / closed loop | Ra turns smoothly. Dal has a sharp turn within its curve |
| 15–17 | Dot, line and curve totals | Sin has one main and two additional curves |
| 18 | Small hamzah marker | The mark in Kaf is separate from the angled line |

## 2. What the mathematics retains

Write the core as $x=(t,N,K,Q)$, with block lengths 1, 3, 5 and 5. Let $C(x)=(t,\sum N,\sum K,\sum Q)$. The core distinguishes 28 letters. Replacing the classes with $C$ leaves 24 profiles. The four merged pairs isolate the effect of a single change of class.

| Pair | Class change | Common profile | Squared norm of each | Core cosine |
| --- | --- | --- | ---: | ---: |
| Jim / Kha | Nb to Na | (3,1,1,1) | 12 | 11/12 |
| Dal / Ra | Qa to Qs | (1,0,0,1) | 2 | 1/2 |
| Dzal / Zay | Qa to Qs | (1,1,0,1) | 3 | 2/3 |
| Tha / Mim | Ks to Kc | (4,0,1,1) | 18 | 17/18 |

In each pair one count rises by one and another falls by one. The squared Euclidean distance is therefore 2. If both squared norms equal $m$, expanding the distance gives $2=2m-2\langle x,y\rangle$. The cosine is $(m-1)/m$. The vector angle compares **two** records. The composition angle $\operatorname{atan2}(A_Q,A_K)$ describes one record in the line–curve plane. Neither angle replaces the path turning used to construct the record.

The [constraints](../src/hijaiyyah/core/guards.py) check the three totals and require $t\ge U=Q_x+Q_s+Q_a+4Q_c$. A positive $K_s$ or $K_c$ requires $Q_c\ge1$. Addition preserves the equations, the inequality and both implications over nonnegative integers. This supplies an additive model for aggregating letters. Aggregation discards order. Preserve an ordered sequence when order matters.

## 3. From the mathematical object to memory

[Hybit](../src/hijaiyyah/core/hybit.py) stands for *Hijaiyyah Hyperdimensional Bit Integration Technology*. In this implementation binary fields carry the structured value. The [ROM format](../src/hijaiyyah/core/rom.py) places the first coordinate in the high nibble of the first byte. For field width $b$ and zero-based index $j$, the shift is $b(17-j)$. Every value must fit its field.

| Representation | Width | Purpose |
| --- | ---: | --- |
| HM28 ROM record | 18 × 4 = 72 bits | Store one reference letter in 9 bytes |
| HCPU letter register | 18 × 8 = 144 bits | Hold componentwise results within a finite range |
| H-ISA instruction | 32 bits | Select an operation and its operands |

For Jim the ROM record is `30 10 01 00 01 00 00 11 10`. The first nibble records turning level 3. The inside dot occupies field 3, the accompanying line field 6 and the main curve field 10. Kha instead has the dot in field 2. The field position carries the class. Reading back a vector identifies a row in the fixed inventory. The original drawing still depends on the reference assets.

Keep arithmetic within field boundaries. For example, two copies of Haa have a combined turning count of 16. A 4-bit field cannot hold that sum. Adding packed integers without a range check can propagate a carry into another field.

## 4. What executes

The [assembler](../src/hijaiyyah/hisa/assembler.py) translates the example to words. Starting with a zero accumulator, the [letter instruction](../src/hijaiyyah/hisa/opcodes.py) adds its vector to H0. HLOAD places Jim, row 5, in H1. HDOT multiplies and sums the first 14 corresponding fields and writes the scalar to R1.

| First instruction | Turning | Dot | Line | Curve | Expected R1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| L_JIM (0xE4) | 9 | 1 | 1 | 1 | 12 |
| L_KHA (0xE6) | 9 | 0 | 1 | 1 | 11 |

The [software machine](../src/hijaiyyah/hisa/machine.py) and [RTL arithmetic unit](../rtl/hcpu_codex_alu.v) can be compared using the same assembled program. The all-letter check separately loads both operands with HLOAD and compares all 784 ordered products, including the diagonal, against a direct sum from the CSV. This avoids assuming that the accelerated instruction is correct just because two presentations show the same output.

For a higher-level path, follow the [LISAN pipeline](../src/hijaiyyah/lisan/pipeline.py), [compiler](../src/hijaiyyah/lisan/compiler.py) and [compiler evidence](../evidence/compiler/FULL_COMPILER_REPORT.md). The [Lean simulation theorem](../bahasa-hijaiyyah/hasil/formal/Simulation.lean) quantifies over well-formed finite two-counter programs, valid initial states and every natural step count. A finite processor also needs word, memory and control-flow conditions. The theorem concerns the abstract interpreter.

## 5. What a laboratory can check

| Question | Evidence and boundary |
| --- | --- |
| Are shape measurements reproducible? | Compare independent classifications field by field. A matching file digest establishes identity of supplied data only |
| Does the encoding agree? | Require 28 distinct cores, 28 valid rows, identical byte round trips and four specified pairs under aggregation |
| Does execution agree? | Compare the two Jim/Kha outcomes in software and RTL, then test all 784 products in software |
| What reached a board? | The [board matrix](../evidence/physical_board/TEST_MATRIX.csv) lists 12 boundary programs and 16 LISAN examples. The [RET report](../evidence/ret/RET_FPGA_REPORT.md) covers 73 runs of 10 cases. The combined 101 observations include repetitions. The [earlier 19 programs](../bahasa-hijaiyyah/hasil/data/programs.csv) belong to a separate build |
| What remains open? | [Synthesis](../evidence/synthesis/EQUIVALENCE_REPORT.md) covers 19 of 24 attempted units under board options and 21 under restricted options. [Routing](../evidence/routing/ROUTED_EQUIVALENCE_REPORT.md) and [bitstream](../evidence/bitstream/SEMANTIC_EQUIVALENCE_REPORT.md) checks have limited scope. See [open obligations](../evidence/end_to_end/OPEN_OBLIGATIONS.md) |

The Jim/Kha example above is a software and RTL experiment. For a physical replication, record the commit, tool versions, synthesis options, device, bitstream digest, clock, input and captured output. Separate static timing from measured execution and report disagreements with a minimal reproducer. Respect the [licence](../LICENSE) when planning reuse or distribution.
