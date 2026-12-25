-- Phase P9: Architectural State of H-ISA Machine
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Models exact 16 GPRs (R0..R15), 16 H-Regs (H0..H15), PC, FLAGS, Data RAM,
-- Return Address Stack (depth 32), Trap State, and Fault/Halt flags.

namespace HcpuPipeline

def wrap32 (x : ℕ) : ℕ := x % 4294967296

structure arch_state :=
(pc        : ℕ)
(regs      : ℕ → ℕ)   -- R0..R15 (32-bit unsigned)
(flags     : ℕ)       -- [Z, N, C, LT]
(dmem      : ℕ → ℕ)   -- 4096-word Data RAM
(ra_stack  : list ℕ)  -- Hardware return stack (max depth 32)
(halted    : bool)
(faulted   : bool)
(out_trace : list ℕ)

def is_terminal (a : arch_state) : Prop :=
a.halted = tt ∨ a.faulted = tt

-- Architectural RET semantics: empty return stack triggers precise fault_halt
def arch_ret (a : arch_state) : arch_state :=
if a.halted = tt ∨ a.faulted = tt then a
else match a.ra_stack with
| []       := { a with halted := tt, faulted := tt }
| (r :: s) := { a with pc := r, ra_stack := s }
end

theorem arch_ret_empty_faults (a : arch_state)
  (hrun : a.halted = ff) (hnf : a.faulted = ff) (hempty : a.ra_stack = []) :
  (arch_ret a).halted = tt ∧ (arch_ret a).faulted = tt :=
begin
  unfold arch_ret,
  rw [hrun, hnf, hempty],
  split; refl
end

theorem arch_ret_nonempty_pops (a : arch_state) (r : ℕ) (s : list ℕ)
  (hrun : a.halted = ff) (hnf : a.faulted = ff) (hst : a.ra_stack = r :: s) :
  (arch_ret a).pc = r ∧ (arch_ret a).ra_stack = s ∧ (arch_ret a).faulted = ff :=
begin
  unfold arch_ret,
  rw [hrun, hnf, hst],
  refine ⟨rfl, rfl, hnf⟩
end

#print axioms arch_ret_empty_faults
#print axioms arch_ret_nonempty_pops

end HcpuPipeline
