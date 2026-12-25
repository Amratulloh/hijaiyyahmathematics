# Phase P4 — Complete HCPU Opcode Formal Verification Report

- **Generated (UTC):** `2026-12-24T15:53:52.358300+00:00`
- **Engine:** SymbiYosys + Bitwuzla over production `rtl/hcpu_decode.v`, `rtl/hcpu_execute.v`, `rtl/hcpu_mul.v`, `rtl/hcpu_rom.v`, `rtl/hcpu_guard.v`, `rtl/hcpu_hisab.v`.
- **Coverage:** **`84/84` RTL-implemented opcodes symbolically verified** (`21` software-only opcodes explicitly separated).
- **Proof Scope (Honest Boundary):** Symbolic single-instruction 2-stage decode+execute BMC (depth 5, all symbolic 32-bit/144-bit operands, supervisor mode, no stall/flush). Unbounded sequential k-induction additionally holds for `CALL`/`RET`/`HALT` in `formal/ret/ret_inductive_prove.sby`. Full 5-stage pipeline retirement induction belongs to Phase P9.

## Family Summary & Negative Controls

| Family | Opcodes | Symbolic Proof | Negative Control | Description |
|---|---:|---|---|---|
| `System_Arithmetic_Bitwise_Shift` | 23 | **PASS** | **PASS (refuted)** | XOR specification mutated to OR -> MUST FAIL |
| `Compare_Branch_ControlFlow` | 9 | **PASS** | **PASS (refuted)** | CMP FLAG_Z polarity inverted -> MUST FAIL |
| `Memory_Stack_IO_HaltErr` | 7 | **PASS** | **PASS (refuted)** | EMITS enable negated -> MUST FAIL |
| `Codex_Guard_HISAB` | 17 | **PASS** | **PASS (refuted)** | CZERO identity mutated to 1 -> MUST FAIL |
| `Native_28_Hijaiyyah_Letters` | 28 | **PASS** | **PASS (refuted)** | Letter ROM 1-based offset dropped (+0 instead of +1) -> MUST FAIL |

Full per-opcode table: `evidence/hcpu/OPCODE_MATRIX.csv`.
