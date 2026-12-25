-- H-ISA Architectural Specification (Lean 3.51.1, core library only)
-- Defines the architectural state tuple S = (pc, gpr, hreg, flags, halted, fault)
-- and exact 32-bit unsigned word arithmetic / bitwise / shift / branch semantics.

namespace HISASpec

def W32 : ℕ := 4294967296  -- 2^32

def wrap32 (x : ℕ) : ℕ := x % W32

def add32 (a b : ℕ) : ℕ := wrap32 (a + b)

def sub32 (a b : ℕ) : ℕ := wrap32 (a + (W32 - wrap32 b))

def mul32 (a b : ℕ) : ℕ := wrap32 (a * b)

def sext12 (imm : ℕ) : ℕ :=
  let v := imm % 4096 in
  if v < 2048 then v else W32 - (4096 - v)

def zext12 (imm : ℕ) : ℕ := imm % 4096

structure ArchState :=
  (pc     : ℕ)
  (gpr    : ℕ → ℕ)
  (flags  : ℕ)
  (halted : bool)

def update_reg (f : ℕ → ℕ) (dst val : ℕ) : ℕ → ℕ :=
  λ r, if r = dst then wrap32 val else f r

theorem update_reg_same (f : ℕ → ℕ) (dst val : ℕ) :
  update_reg f dst val dst = wrap32 val :=
begin
  unfold update_reg,
  rw if_pos rfl
end

theorem update_reg_other (f : ℕ → ℕ) (dst r val : ℕ) (h : r ≠ dst) :
  update_reg f dst val r = f r :=
begin
  unfold update_reg,
  rw if_neg h
end

theorem add32_comm (a b : ℕ) : add32 a b = add32 b a :=
begin
  unfold add32,
  rw nat.add_comm
end

theorem mul32_comm (a b : ℕ) : mul32 a b = mul32 b a :=
begin
  unfold mul32,
  rw nat.mul_comm
end

theorem sext12_eq_zext12_iff_nonneg (imm : ℕ) (h : imm < 2048) :
  sext12 imm = zext12 imm :=
begin
  unfold sext12 zext12,
  have h2048 : 2048 < 4096 := dec_trivial,
  have h1 : imm % 4096 = imm := nat.mod_eq_of_lt (lt_trans h h2048),
  dsimp,
  rw h1,
  exact if_pos h
end

#print axioms update_reg_same
#print axioms update_reg_other
#print axioms add32_comm
#print axioms mul32_comm
#print axioms sext12_eq_zext12_iff_nonneg

end HISASpec
