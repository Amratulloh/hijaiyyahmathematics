-- Phase P9: Architectural Retirement, Progress, Exceptions & Loader Obligations
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace HcpuRetirement

structure retire_event :=
(valid : bool)
(pc    : ℕ)
(fault : bool)
(halt  : bool)

-- Single-issue 5-stage pipeline retires at most one architectural instruction per cycle
def retire_well_formed (ev : retire_event) : Prop :=
ev.valid = ff → ev.fault = ff ∧ ev.halt = ff

-- If halt_squash is asserted, no younger instruction in IF/ID/EX may retire
def halt_squash_invariant (halted : bool) (next_retire_valid : bool) : Prop :=
halted = tt → next_retire_valid = ff

theorem halted_suppresses_retirement (h : bool) (v : bool)
  (hinv : halt_squash_invariant h v) (hh : h = tt) : v = ff :=
hinv hh

-- Bounded progress (liveness): prevents a permanently stalled pipeline from
-- vacuously satisfying safety-only stuttering refinement.
def bounded_stutter_progress {H : Type}
  (rank : H → ℕ)
  (pipe_step : H → H → Prop)
  (retires : H → H → Prop) : Prop :=
∀ h h', pipe_step h h' → retires h h' ∨ rank h' < rank h

theorem progress_no_infinite_stutter_at_zero {H : Type}
  (rank : H → ℕ)
  (pipe_step : H → H → Prop)
  (retires : H → H → Prop)
  (hprog : bounded_stutter_progress rank pipe_step retires)
  (h h' : H) (hstep : pipe_step h h') (hz : rank h = 0) :
  retires h h' :=
begin
  cases hprog h h' hstep with hret hlt,
  { exact hret },
  { rw hz at hlt, exact absurd hlt (nat.not_lt_zero _) }
end

#print axioms halted_suppresses_retirement
#print axioms progress_no_infinite_stutter_at_zero

end HcpuRetirement
