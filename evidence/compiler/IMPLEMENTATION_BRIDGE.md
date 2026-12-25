# Implementation Bridge — Phase P8 (LISAN Compiler)

- **Selected Bridge:** **Option B — Verified Translation Validation** combined with **Z3 `QF_BV` Backend Component Proofs** and **Lean 3.51.1 Core Specifications**.
- **Justification:** The production LISAN compiler (`src/hijaiyyah/lisan/compiler.py`, 1,804 lines of Python) is complex and evolving. Rather than falsely claiming that a standalone Lean model proves the untrusted Python implementation, we:
  1. Prove the soundness of translation validation in `formal/compiler/TranslationValidation.lean` (`validated_compile_correct`).
  2. Discharge exact backend invariants (`_emit_load_imm` across all $2^{32}$ literals, pairwise Data RAM region disjointness across `0x000..0xFFF`, 32-bit ALU/comparison laws) directly in **Z3 `QF_BV`**.
  3. Validate every compiled program (`16/16` official `.hij` examples + `28/28` Hijaiyyah letters) against the reference `LisanEvaluator`, `HVM`, `HISAMachine`, and `HPG1` container checks.
  4. Enforce 3 mandatory negative controls (broken literal shift, overlapping RAM region, mutated bytecode) that all fail cleanly.
- **Remaining Obligation:** Live `lean` 3.51.1 type-checking of the new `.lean` files (blocked only by Lean 3.51.1 binary absence on this host) and symbolic CFG equivalence for arbitrary user-supplied loops/heap programs.
