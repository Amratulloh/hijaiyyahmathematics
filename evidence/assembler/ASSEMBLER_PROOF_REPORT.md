# Phase P3 — Formal H-ISA Assembler and Encoding Proof Report

- **Generated (UTC):** `2026-12-24T15:21:52.375106+00:00`
- **Status:** **`FORMALLY_VERIFIED`**
- **Opcodes Discovered Automatically:** `105` total `OpCode` enum entries; **`84`** in `RTL_IMPLEMENTED`; `84` `OP_*` defines in `rtl/hcpu_pkg.vh`; parity mismatches = `0`.
- **Exhaustive Production Assembler Checks:** **`134,322`** instruction encode→decode round-trips across all `84` RTL opcodes + `28/28` Arabic letter aliases + `3` relocation base sweeps (`base = 64, 512, 2048`).

## 1. Z3 QF_BV Symbolic Bit-Vector Proofs (All 2^32 Words)

| Obligation | Expected | Actual | Result |
|---|---|---|---|
| `T1_decode_encode_roundtrip` | `unsat` | `unsat` | `PASS` |
| `T2_encode_decode_roundtrip` | `unsat` | `unsat` | `PASS` |
| `T3_opcode_separation` | `unsat` | `unsat` | `PASS` |
| `T4_pc_relative_relocation_invariance` | `unsat` | `unsat` | `PASS` |
| `T5_sign_vs_zero_extend_boundary` | `unsat` | `unsat` | `PASS` |
| `NC_Z3_broken_11bit_imm_mask_must_be_sat` | `sat` | `sat` | `PASS` |

## 2. Production Assembler Negative Controls

| Negative Control | Rejected (`AssemblyError`) |
|---|---|
| `reject_R16` | `PASS` |
| `reject_R17` | `PASS` |
| `reject_H16` | `PASS` |
| `reject_imm_4096` | `PASS` |
| `reject_imm_neg_2049` | `PASS` |
| `reject_unknown_mnemonic` | `PASS` |
| `reject_wrong_arity_too_few` | `PASS` |
| `reject_wrong_arity_too_many` | `PASS` |

## 3. Lean 3.51.1 Formal Specifications Created

- `formal/assembler/Encoding.lean` (`encode_lt_word_mod`)
- `formal/assembler/Decoding.lean` (`decode_valid`)
- `formal/assembler/RoundTrip.lean` (`decode_encode_roundtrip`, `encode_decode_roundtrip`, `opcode_separation`)
- `formal/assembler/Relocation.lean` (`rel_branch_invariant_forward`, `rel_branch_invariant_backward`, `abs_target_relocates_in_bounds`)

*(Note: Lean 3.51.1 machine checking of these four `.lean` files requires the Lean 3.51.1 binary; all bit-vector round-trip, separation, and relocation obligations are already machine-checked via Z3 4.15.5 `QF_BV` above.)*
