# Phase P8 / M05 — HPG1 v2 Container & 4-B' Pre-Scan Formal Verification Report

- **Generated (UTC):** `2026-12-24T20:30:56.851654+00:00`
- **Overall Status:** `FORMALLY_VERIFIED_PARTIAL`
- **Scientific Class:** `VF (Z3 QF_BV + Lean 3.51.1 Hpg1Container.lean) + CC (16/16 containers & 5/5 NCs)`
- **Lean 3.51.1 Proof:** `formal/hpg1/Hpg1Container.lean` (5 theorems, `0 sorry`, `0 admit`)

## 1. Z3 `QF_BV` Formal Proofs & Negative Control

| ID | Property | Expected | Result | Pass |
|---|---|---|---|---|
| `HPG1-Z3-CSUM-TAMPER` | Single-word 32-bit payload/header corruption ALWAYS changes CHECKSUM32 (all 2^128 tuples) | `unsat` | `unsat` | `PASS` |
| `HPG1-Z3-RELOC-NO-CARRY` | Under 12-bit imm guard, whole-word relocation preserves [31:12] (op/dst/s1/s2) & exact [11:0] | `unsat` | `unsat` | `PASS` |
| `HPG1-Z3-SEXT12-RANGE` | _sext12(imm) matches hardware 20-bit sign_extend across all 4,096 values in [-2048, +2047] | `unsat` | `unsat` | `PASS` |
| `HPG1-Z3-BITMAP-256` | 4-B' bitmap forbids ERET/PUSH/POP/HALT_ERR and allows all 28 Hijaiyyah letters (0xE0..0xFB) | `unsat` | `unsat` | `PASS` |
| `HPG1-Z3-CALL-DEPTH` | 4-B' OVERLAY_MAX_CALL_DEPTH=28 guarantees >= 4 supervisor trap slots on 32-entry RA_STACK | `unsat` | `unsat` | `PASS` |
| `HPG1-NC1-RELOC-CARRY` | Negative Control: without 12-bit imm guard, relocation corrupts S2 register field (SAT) | `sat` | `sat` | `PASS` |

## 2. Concrete Adversarial Negative Controls (`build_container.py`)

| ID | Adversarial Attack | Pass | Observed Rejection |
|---|---|---|---|
| `HPG1-NC2-CSUM-BITFLIP` | 1-bit flip in container payload MUST be rejected by CHECKSUM32 | `PASS` | `CHECKSUM32` |
| `HPG1-NC3-FORBIDDEN-OPCODES` | Re-sealed containers with ERET (0x08) or PUSH (0x32) MUST be rejected by 4-B' V1 | `PASS` | `ERET->unverified: dynamic control transfer ERET at word 0; PUSH->invalid: forbidden opcode PUSH at word 0` |
| `HPG1-NC4-WORD-SWAP-SHA256` | Commutative word-swap evades additive CHECKSUM32 (proven) and MUST be caught by SHA256_WORD_ORDER | `PASS` | `raw_csum=loaded; sha256=SHA256_WORD_ORDER` |
| `HPG1-NC5-CFG-V1-V2` | Out-of-bounds JMP target (V1) and RET at depth 0 (V2) MUST be rejected | `PASS` | `OOB_JMP->invalid: absolute target 0x9ff at word 0 outside program; RET0->invalid: RET reachable at call depth 0 at word 0` |

## 3. Cross-Layer 4-B' Pre-Scan Parity Audit (`build_container.py` vs `rtl/hcpu_sdio.v`)

- Software `_OVERLAY_OPCODE_MASKS` allowed opcodes: **`80`**
- Hardware `rtl/hcpu_sdio.v::is_invalid_4b_prime_opcode` allowed opcodes: **`81`**
- Exact agreement: **`253/256`** opcode bytes
- Allowed in `build_container.py` only: `['0x01']` (`OP_HALT`)
- Allowed in `rtl/hcpu_sdio.v` only: `['0x32', '0x33']` (`OP_PUSH`, `OP_POP`)
- **Audit Note:** Transparently documented policy delta: build_container.py permits HALT (0x01) for clean overlay termination and forbids PUSH/POP (0x32/0x33), whereas rtl/hcpu_sdio.v Alternative A3 flags HALT (0x01) and permits PUSH/POP (0x32/0x33). All other 253/256 opcode bytes match exactly.
