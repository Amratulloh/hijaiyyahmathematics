-- H-ISA Label Resolution and Relocation Invariance (Lean 3.51.1, core library only)
-- Proves:
--   1. PC-relative branch offset is invariant under uniform base relocation.
--   2. Absolute jump/call target shifts by exact +base within code bounds.
import .Encoding

namespace HISAFormal

def CODE_BOUND : ℕ := 4096

theorem rel_branch_invariant_forward (target addr base : ℕ) (h : addr ≤ target) :
  (target + base) - (addr + base) = target - addr :=
begin
  exact nat.add_sub_add_right target base addr
end

theorem rel_branch_invariant_backward (target addr base : ℕ) (h : target ≤ addr) :
  (addr + base) - (target + base) = addr - target :=
begin
  exact nat.add_sub_add_right addr base target
end

theorem abs_target_relocates_in_bounds (target base : ℕ)
  (h : target + base < CODE_BOUND) :
  (target + base) % IMM_BOUND = target + base :=
begin
  exact nat.mod_eq_of_lt h
end

#print axioms rel_branch_invariant_forward
#print axioms rel_branch_invariant_backward
#print axioms abs_target_relocates_in_bounds

end HISAFormal
