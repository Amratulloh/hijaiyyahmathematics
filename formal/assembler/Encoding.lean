-- H-ISA 32-bit Instruction Word Encoding Specification (Lean 3.51.1, core library only)
-- Layout per rtl/hcpu_pkg.vh and src/hijaiyyah/hisa/assembler.py:
--   bits [31:24] : op  (8 bits, 0..255)
--   bits [23:20] : dst (4 bits, 0..15)
--   bits [19:16] : s1  (4 bits, 0..15)
--   bits [15:12] : s2  (4 bits, 0..15)
--   bits [11:0]  : imm (12 bits, 0..4095)

namespace HISAFormal

def OP_BOUND  : ℕ := 256
def REG_BOUND : ℕ := 16
def IMM_BOUND : ℕ := 4096

def SHIFT_IMM : ℕ := 4096        -- 2^12
def SHIFT_S2  : ℕ := 65536       -- 2^16
def SHIFT_S1  : ℕ := 1048576     -- 2^20
def SHIFT_DST : ℕ := 16777216    -- 2^24
def WORD_MOD  : ℕ := SHIFT_IMM * (REG_BOUND * (REG_BOUND * (REG_BOUND * OP_BOUND)))  -- 2^32 = 4294967296

structure InstrFields :=
  (op  : ℕ)
  (dst : ℕ)
  (s1  : ℕ)
  (s2  : ℕ)
  (imm : ℕ)

def valid_fields (f : InstrFields) : Prop :=
  f.op < OP_BOUND ∧
  f.dst < REG_BOUND ∧
  f.s1 < REG_BOUND ∧
  f.s2 < REG_BOUND ∧
  f.imm < IMM_BOUND

def encode_fields (f : InstrFields) : ℕ :=
  f.imm +
  SHIFT_IMM * (f.s2 +
  REG_BOUND * (f.s1 +
  REG_BOUND * (f.dst +
  REG_BOUND * f.op)))

theorem encode_lt_word_mod (f : InstrFields) (hv : valid_fields f) :
  encode_fields f < WORD_MOD :=
begin
  have hop  : f.op  < OP_BOUND  := hv.1,
  have hdst : f.dst < REG_BOUND := hv.2.1,
  have hs1  : f.s1  < REG_BOUND := hv.2.2.1,
  have hs2  : f.s2  < REG_BOUND := hv.2.2.2.1,
  have himm : f.imm < IMM_BOUND := hv.2.2.2.2,
  unfold encode_fields SHIFT_IMM REG_BOUND OP_BOUND IMM_BOUND WORD_MOD at *,
  have h1 : f.dst + 16 * f.op < 16 * 256,
  { have : 16 * f.op + 16 ≤ 16 * 256 := nat.mul_le_mul_left 16 hop,
    exact lt_of_lt_of_le (by { rw nat.add_comm, exact nat.add_lt_add_left hdst _ }) this },
  have h2 : f.s1 + 16 * (f.dst + 16 * f.op) < 16 * (16 * 256),
  { have : 16 * (f.dst + 16 * f.op) + 16 ≤ 16 * (16 * 256) := nat.mul_le_mul_left 16 h1,
    exact lt_of_lt_of_le (by { rw nat.add_comm, exact nat.add_lt_add_left hs1 _ }) this },
  have h3 : f.s2 + 16 * (f.s1 + 16 * (f.dst + 16 * f.op)) < 16 * (16 * (16 * 256)),
  { have : 16 * (f.s1 + 16 * (f.dst + 16 * f.op)) + 16 ≤ 16 * (16 * (16 * 256)) := nat.mul_le_mul_left 16 h2,
    exact lt_of_lt_of_le (by { rw nat.add_comm, exact nat.add_lt_add_left hs2 _ }) this },
  have h4 : f.imm + 4096 * (f.s2 + 16 * (f.s1 + 16 * (f.dst + 16 * f.op))) < 4096 * (16 * (16 * (16 * 256))),
  { have : 4096 * (f.s2 + 16 * (f.s1 + 16 * (f.dst + 16 * f.op))) + 4096 ≤ 4096 * (16 * (16 * (16 * 256))) := nat.mul_le_mul_left 4096 h3,
    exact lt_of_lt_of_le (by { rw nat.add_comm, exact nat.add_lt_add_left himm _ }) this },
  exact h4
end

#print axioms encode_lt_word_mod

end HISAFormal
