-- H-ISA Instruction Word Round-Trip Theorems (Lean 3.51.1, core library only)
-- Proves:
--   1. decode_word (encode_fields f) = f           for all valid_fields f
--   2. encode_fields (decode_word w) = w           for all w < 2^32
--   3. f1.op ≠ f2.op -> encode_fields f1 ≠ encode_fields f2  (opcode separation)
import .Decoding

namespace HISAFormal

lemma mod_add_mul_cancel (a b m : ℕ) (ha : a < m) : (a + m * b) % m = a :=
begin
  rw [nat.add_mul_mod_self_left, nat.mod_eq_of_lt ha]
end

lemma div_add_mul_cancel (a b m : ℕ) (ha : a < m) : (a + m * b) / m = b :=
begin
  have hm : 0 < m := lt_of_le_of_lt (nat.zero_le a) ha,
  rw [nat.add_mul_div_left _ _ hm, nat.div_eq_of_lt ha, nat.zero_add]
end

theorem decode_encode_roundtrip (f : InstrFields) (hv : valid_fields f) :
  decode_word (encode_fields f) = f :=
begin
  cases f with op dst s1 s2 imm,
  have hop  : op  < OP_BOUND  := hv.1,
  have hdst : dst < REG_BOUND := hv.2.1,
  have hs1  : s1  < REG_BOUND := hv.2.2.1,
  have hs2  : s2  < REG_BOUND := hv.2.2.2.1,
  have himm : imm < IMM_BOUND := hv.2.2.2.2,
  unfold decode_word encode_fields,
  dsimp,
  rw [mod_add_mul_cancel imm _ SHIFT_IMM himm],
  rw [div_add_mul_cancel imm _ SHIFT_IMM himm],
  rw [mod_add_mul_cancel s2 _ REG_BOUND hs2],
  rw [div_add_mul_cancel s2 _ REG_BOUND hs2],
  rw [mod_add_mul_cancel s1 _ REG_BOUND hs1],
  rw [div_add_mul_cancel s1 _ REG_BOUND hs1],
  rw [mod_add_mul_cancel dst _ REG_BOUND hdst],
  rw [div_add_mul_cancel dst _ REG_BOUND hdst],
  rw [nat.mod_eq_of_lt hop]
end

lemma div_lt_of_lt_mul_core (a b c : ℕ) (h : a < b * c) : a / b < c :=
begin
  cases lt_or_ge (a / b) c with hlt hge,
  { exact hlt },
  { exfalso,
    have h1 : b * c ≤ b * (a / b) := nat.mul_le_mul_left b hge,
    have h2 : b * (a / b) ≤ a := by { rw nat.mul_comm, exact nat.div_mul_le_self a b },
    exact not_lt_of_ge (le_trans h1 h2) h }
end

theorem encode_decode_roundtrip (w : ℕ) (hw : w < WORD_MOD) :
  encode_fields (decode_word w) = w :=
begin
  unfold decode_word encode_fields,
  dsimp,
  have hq4 : w / SHIFT_IMM / REG_BOUND / REG_BOUND / REG_BOUND < OP_BOUND,
  { unfold SHIFT_IMM REG_BOUND OP_BOUND WORD_MOD at *,
    have h1 : w / 4096 < 16 * (16 * (16 * 256)) := div_lt_of_lt_mul_core w 4096 _ hw,
    have h2 : w / 4096 / 16 < 16 * (16 * 256) := div_lt_of_lt_mul_core _ 16 _ h1,
    have h3 : w / 4096 / 16 / 16 < 16 * 256 := div_lt_of_lt_mul_core _ 16 _ h2,
    exact div_lt_of_lt_mul_core _ 16 _ h3 },
  rw [nat.mod_eq_of_lt hq4],
  rw [nat.mod_add_div],
  rw [nat.mod_add_div],
  rw [nat.mod_add_div],
  rw [nat.mod_add_div]
end

theorem opcode_separation (f1 f2 : InstrFields)
  (hv1 : valid_fields f1) (hv2 : valid_fields f2)
  (hne : f1.op ≠ f2.op) :
  encode_fields f1 ≠ encode_fields f2 :=
begin
  intro heq,
  have hdec := congr_arg decode_word heq,
  rw [decode_encode_roundtrip f1 hv1, decode_encode_roundtrip f2 hv2] at hdec,
  exact hne (congr_arg InstrFields.op hdec)
end

#print axioms decode_encode_roundtrip
#print axioms encode_decode_roundtrip
#print axioms opcode_separation

end HISAFormal
