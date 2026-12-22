# Formal Architectural Specification — `CALL` (0x2E) and `RET` (0x2F)

## 1. Architectural State Space

Define the architectural state of HCPU as the tuple:

$$S = (\text{PC},\; R,\; H,\; \text{RAM},\; \text{RS},\; \text{SP},\; \text{FLAGS},\; \text{UART},\; \text{HALTED},\; \text{FAULT})$$

where:
- $\text{PC} \in [0, 4095]$ (`CODE_ADDR_W = 12`): Program Counter (word address).
- $R : \{0,\dots,15\} \to \mathbb{Z}_{2^{32}}$: General-Purpose Registers (`R0`..`R15`; `R0` is a normal read/write GPR).
- $H : \{0,\dots,15\} \to (\mathbb{Z}_{2^8})^{18} \times \{0,1\}$: 18-dimensional Codex Hybit registers (`H0`..`H15`) with per-register sticky 8-bit lane overflow bit.
- $\text{RAM} : \{0,\dots,3839\} \to \mathbb{Z}_{2^{32}}$: Data memory (`0x000..0xEFF`; `0xFE0..0xFFF` is MMIO peripheral window).
- $\text{RS} : \{0,\dots,31\} \to [0, 4095]$: Dedicated hardware return-address stack (`RA_DEPTH = 32`), strictly isolated from the `PUSH`/`POP` data stack (`STACK_DEPTH = 256`).
- $\text{SP} \in \{0,\dots,32\}$ (`RA_PTR_W = 6`): Return stack pointer (`SP = 0` means empty; `SP = 32` means full).
- $\text{FLAGS} \in \mathbb{Z}_{2^8}$: Status flags (`bit 0 = G`, `bit 1 = Z`, `bit 2 = O`, `bit 3 = LT`).
- $\text{UART} \in (\mathbb{Z}_{2^8})^*$: Ordered byte sequence emitted on UART TX (`PRINT` decimal ASCII + `\n`, `EMITS` raw byte stream).
- $\text{HALTED} \in \{\text{false}, \text{true}\}$: Latched terminal execution state.
- $\text{FAULT} \in \{\text{NONE}, \text{HC-01}, \text{HC-02}, \text{HC-03}, \text{HC-04}, \text{HC-05}, \text{ILLEGAL}\}$: Logical fault classification.

## 2. Transition Contracts

All contracts below are validated against `docs/HISA_SPEC.md` (§6.1, lines 495–496), `rtl/hcpu_pkg.vh` (`RA_DEPTH = 32`, `OP_CALL = 8'h2E`, `OP_RET = 8'h2F`), and `rtl/hcpu_execute.v`.

### 2.1 Absorbing Halted State
If $\text{HALTED} = \text{true}$, then for every subsequent step:
$$S' = S$$
No instruction may modify $R$, $H$, $\text{RAM}$, $\text{RS}$, $\text{SP}$, $\text{FLAGS}$, or $\text{UART}$.

### 2.2 Valid `RET` (`0x2F`, $\text{HALTED} = \text{false}$, $\text{SP} > 0$)
- $\text{PC}' = \text{RS}[\text{SP} - 1]$
- $\text{SP}' = \text{SP} - 1$
- $\text{HALTED}' = \text{false},\; \text{FAULT}' = \text{NONE}$
- $R, H, \text{RAM}, \text{FLAGS}, \text{UART}$ and the `PUSH`/`POP` data stack are unchanged.

### 2.3 Faulting `RET` Underflow (`0x2F`, $\text{HALTED} = \text{false}$, $\text{SP} = 0$)
- $\text{HALTED}' = \text{true}$
- $\text{FAULT}' = \text{HC-05}$
- $\text{SP}' = 0$ (strictly no underflow wraparound to `6'd63`)
- $\text{PC}' = \text{PC}$ (logical fault PC points to the faulting `RET` instruction; no wild branch is taken)
- **Strict Younger-Instruction Suppression:** Every instruction younger than the faulting `RET` in program order (at `PC+1`, `PC+2`, ...) produces **zero** architectural side effects (no GPR/H-Reg write, no RAM `STORE`, no `UART` byte, no `RA` push, no `FLAGS` mutation).
- **Older-Instruction Completion:** Every valid older instruction preceding `RET` (e.g., `MOVI`, `STORE`, `PRINT 1234`) completes and commits normally before `HALTED` freezes the machine.

### 2.4 Valid `CALL` (`0x2E`, $\text{HALTED} = \text{false}$, $\text{SP} < 32$)
- $\text{RS}'[\text{SP}] = (\text{PC} + 1) \bmod 4096$
- $\text{SP}' = \text{SP} + 1$
- $\text{PC}' = \text{IMM}_{11:0}$ (zero-extended absolute word address)
- $\text{HALTED}' = \text{false},\; \text{FAULT}' = \text{NONE}$

### 2.5 Faulting `CALL` Overflow (`0x2E`, $\text{HALTED} = \text{false}$, $\text{SP} = 32$)
- $\text{HALTED}' = \text{true}$
- $\text{FAULT}' = \text{HC-04}$
- $\text{SP}' = 32$, $\text{RS}' = \text{RS}$ (no illegal overwrite or wraparound)
- $\text{PC}' = \text{PC}$ (no jump to target)
- Younger instructions are completely suppressed; older instructions complete cleanly.

### 2.6 PC Semantics and Logical vs. Physical Fault Observability

- **PC on fault:** In the formal architectural specification (`IndependentRefModel` and `RetSemantics.lean`), `PC'` remains at the faulting instruction's own address (`own_pc`) because the instruction did not complete normally. In `HISAMachine`, `regs.pc` is pre-incremented before `_execute()`, so `regs.pc` rests at `own_pc + 1` while `_halted = True` and `fault_code = "HC-05"` / `"HC-04"`. In pipelined RTL (`hcpu_fetch.v`), `pc` is frozen by `pc_stall = 1` on the fault cycle and `if_pc` is cleared to `0` by `if_flush = 1`. Because `HALTED = true` is terminal (no resume path exists for `HCHECK` faults), `PC` after halt is non-executable; architectural equivalence compares all observable committed state `(HALTED, R, H, RAM, RS[0..SP-1], SP, DATA_SP, FLAGS[3:0], UART)`.
- **Logical `FAULT` vs. physical hardware pins:** The production HCPU core (`rtl/hcpu_top.v`) does not currently expose a dedicated external `fault_code` MMIO register or FPGA output pin; physically, `HC-01`, `HC-04`, and `HC-05` all drive `ex_fault_halt → ex_is_halt → wb_halt → halted = 1` (`led[0]` on Tang Nano 20K). In simulation/formal verification, the logical fault cause is directly observable via internal signals `u_execute.ra_underflow` (`HC-05`), `u_execute.ra_overflow` (`HC-04`), and `u_execute.hload_fault` (`HC-01`). In Python (`HISAMachine.fault_code` and `IndependentRefModel.fault`), the exact string code (`HC-01`, `HC-04`, `HC-05`) is explicitly recorded.
