# LISAN compiler and FPGA verification

**Status — partial.** There is no theorem in this repository establishing equivalence of arbitrary LISAN programs and a physical FPGA. This package proves specific properties of the arithmetic backend, checks individual compiler outputs, and verifies selected decode and execute signals before and after FPGA mapping. The [record](evidence.json) contains tool versions, solver outcomes and input hashes from a successful run. It is an execution record, not a signed certificate.

## What the results mean

| Layer | Evidence | Scope |
| --- | --- | --- |
| Abstract interpreter | [Simulation.lean](../bahasa-hijaiyyah/hasil/formal/Simulation.lean), theorem simulation | Well-formed finite two-counter programs, valid initial states, every number of abstract steps |
| Numeric boundary | [Boundary.lean](Boundary.lean), modular, exact_iff, overflow | Addition of natural numbers agrees with unsigned hardware exactly when the sum is below 2³² |
| Arithmetic compiler model | [Arithmetic.lean](Arithmetic.lean), trace, refine, register_trace, stack_safe | All lists of expression trees built from constants, addition and subtraction, in a word model with an observable PRINT trace |
| Literal generation | [literals.py](literals.py) and Z3 | Symbolic execution of seven paths of the Python R1 literal emitter, over all 32-bit inputs. Exhaustive assembly checks for three immediate templates |
| Individual compilation | [refinement.py](../hom-gui-en/hom_en/refinement.py) | Independent arithmetic parser, macro-to-word matching, HPG1 layout, evaluator and HVM comparisons. Optional RTL simulation |
| RTL and synthesis | [slice.v](slice.v), [check.v](check.v), [prove.ys](prove.ys) | Two SAT obligations against the same independent specification for 11 opcodes on a constrained two-stage datapath |
| Board implementation | Open | No proof of the routed design, bitstream, clock behavior, peripherals or physical execution |

## Mathematical contract

Write W(x) for the least nonnegative residue modulo 2³². Natural-number addition in the finite machine computes W(W(a) + W(b)) = W(a + b). In particular, 4294967295 and 1 both fit in one register, but their sum becomes zero. This rules out an unrestricted equality between natural-number values and a single word. It does not rule out a resource-bounded compiler correctness theorem for word semantics or a multiword implementation.

In the arithmetic model, literal values are reduced by W. Subtraction computes W(a + 2³² − b) on word arguments. For every finite list of expressions E, initial registers a,b,c, stack base p and initial RAM m, the Lean theorem register_trace proves

~~~text
exec (lower (program E)) a b c p m
    = (last_reg E a, p, map eval E)
~~~

The observable is the ordered list of PRINT words and the final stack pointer and accumulator. Scratch registers and dead RAM cells may change. The proof first handles expression compilation with arbitrary continuations and saved operands. The RAM invariant places the top operand at base + length(tail). A store at the first free slot preserves all earlier live slots. The refinement proof tracks R1, R3, R4 and R15 through STORE, ADDI, MOV, LOAD and the ALU operation. The stack_safe theorem separately discharges the address precondition for trees of depth at most 64 with base 1792 and limit 2048. It checks the modeled instructions. The model treats a literal load as one operation and termination as the end of the instruction list.

The Z3 driver calls the production Python statement emitter with a symbolic value. It explores each Boolean branch, checks coverage and searches for an immediate outside 0–4095 or a reconstructed R1 different from its input. The solver returns UNSAT. The Python operator adapter, interpretation of emitted text, SMT translation, solver and assembler checks remain trusted. This is not an extraction of the compiler from Lean.

## Check an actual source file

In **LISAN IDE → Compiler & FPGA**, select **Check demo**. The same program can be pasted into the editor and checked with **Check editor**.

~~~text
صافطحانبخذوطظغعثنبابفطحبنباتنباجصي
~~~

The two statements print W(4294967295 + 1) and W(2 − 4). Expected decimal outputs are 0 and 4294967294. Select **Add RTL to program check** to compare the UART bytes in Icarus Verilog. No board is programmed.

The checker accepts a program delimited by صا and صي with one or more فط statements. Expressions use the prefix operators حا and حب or signed base-28 literals beginning with نب or نت. The checker strips visual whitespace, caps input at 8192 characters and rejects expression nesting above 64. It rejects other language constructs before invoking the production compiler. Compiler resource limits still apply.

For each accepted translation the checker compares every instruction, including the initialization prefix, stack operations, register selection, PRINT and HALT. It checks the HPG1 v2 header, unchanged payload and both loader checks. The evaluator, HVM and optional RTL must halt and emit the independently computed bytes. RTL simulation takes the base-zero instruction words. The loader is not simulated in this path. These concrete checks do not imply universal parser or compiler correctness.

## RTL assumptions

The fixture instantiates the production hcpu_decode, hcpu_execute and hcpu_mul modules. The selector spans MOVI, SHLI, ORI, STORE, PRINT, HALT, ADD, SUB, MOV, ADDI and LOAD. All 24 instruction field bits and both 32-bit register operands are symbolic and may change independently each cycle. There is no reset, flush, stall or user-mode access. Codex, guard, peripheral, hazard and flag inputs have the fixed values in [slice.v](slice.v).

At SAT step 3 the checker compares the instruction from step 1 after two rising edges. It also checks the current register read addresses. Outputs include opcode, selected enables, GPR destination and arithmetic result, STORE address/data, LOAD address and PRINT data. LOAD data arrives later and is outside the property. The same comparison runs on a newly synthesized Gowin GW2A cell netlist of this fixture, without I/O pads, DSP inference, wide LUTs or dedicated ALU cells. One additional run replaces ADD by subtraction in the reference. A counterexample is required. This is a finite pipeline check with symbolic inputs, not an induction over the entire CPU.

## Reproduce

Install the [desktop dependencies](../hom-gui-en/requirements.txt), Lean 3.51.1, Z3, Yosys with Gowin support and Icarus Verilog. Put the executables on PATH. Use HOM_LEAN or the --lean option to select the Lean executable. Run from the repository root.

~~~sh
python -B -X utf8 formal/verify.py
python -B -m pytest -q hom-gui-en/tests
~~~

The first command fails if an obligation fails or a required tool is absent. Only an explicit --record replaces evidence.json after success. The GUI runs without --record. **Archived run** always opens historical evidence. Tool versions and generated netlist hashes can differ across machines. The input list covers selected verification dependencies, not an authenticated toolchain.

## Remaining proof obligations

1. Connect the complete lexer, parser, semantic analysis and CellIR to a semantics for the full language, including errors, loops, memory, calls, I/O and the actual Minsky interpreter source.
2. Prove correspondence of every Python lowering and assembler path to the model, with code, stack, heap and relocation bounds. Prove loading and initial-state establishment.
3. Establish an inductive retirement invariant for fetch, forwarding, stalls, branches, memory, writeback, traps and device I/O. Discharge the step hypothesis of compose_steps with this invariant and prove progress under explicit environment assumptions.
4. Verify the complete top-level design through synthesis, placement, routing, bitstream and device configuration. Record physical observations separately.
