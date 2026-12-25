-- H-ISA 32-bit Instruction Word Decoding Specification (Lean 3.51.1, core library only)
import .Encoding

namespace HISAFormal

def decode_word (w : ℕ) : InstrFields :=
  let imm := w % SHIFT_IMM in
  let q1  := w / SHIFT_IMM in
  let s2  := q1 % REG_BOUND in
  let q2  := q1 / REG_BOUND in
  let s1  := q2 % REG_BOUND in
  let q3  := q2 / REG_BOUND in
  let dst := q3 % REG_BOUND in
  let op  := (q3 / REG_BOUND) % OP_BOUND in
  ⟨op, dst, s1, s2, imm⟩

theorem decode_valid (w : ℕ) : valid_fields (decode_word w) :=
begin
  unfold decode_word valid_fields OP_BOUND REG_BOUND IMM_BOUND SHIFT_IMM,
  have h256  : 0 < 256  := dec_trivial,
  have h16   : 0 < 16   := dec_trivial,
  have h4096 : 0 < 4096 := dec_trivial,
  exact ⟨nat.mod_lt _ h256,
         nat.mod_lt _ h16,
         nat.mod_lt _ h16,
         nat.mod_lt _ h16,
         nat.mod_lt _ h4096⟩
end

#print axioms decode_valid

end HISAFormal
