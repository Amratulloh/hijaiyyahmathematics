-- Phase P8: Control Flow Semantics & Fuel-Bounded Loop Preservation
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace LisanControlFlow

def env := ℕ → ℕ

inductive cf_outcome
| done : env → list ℕ → cf_outcome
| timeout : list ℕ → cf_outcome

def exec_branch (cond : env → bool) (t_branch f_branch : env → env × list ℕ) (e : env) : env × list ℕ :=
if cond e then t_branch e else f_branch e

theorem branch_true (cond : env → bool) (t_b f_b : env → env × list ℕ) (e : env)
  (h : cond e = tt) :
  exec_branch cond t_b f_b e = t_b e :=
by simp [exec_branch, h]

theorem branch_false (cond : env → bool) (t_b f_b : env → env × list ℕ) (e : env)
  (h : cond e = ff) :
  exec_branch cond t_b f_b e = f_b e :=
by simp [exec_branch, h]

-- Fuel-indexed while loop (guarantees total termination in Lean while preserving divergence via timeout)
def exec_while (cond : env → bool) (body : env → env × list ℕ) : ℕ → env → cf_outcome
| 0 e := cf_outcome.timeout []
| (n + 1) e :=
    if cond e then
      let r := body e in
      match exec_while n r.1 with
      | cf_outcome.done e' tr := cf_outcome.done e' (r.2 ++ tr)
      | cf_outcome.timeout tr := cf_outcome.timeout (r.2 ++ tr)
      end
    else
      cf_outcome.done e []

theorem while_exit_immediate (cond : env → bool) (body : env → env × list ℕ) (n : ℕ) (e : env)
  (h : cond e = ff) :
  exec_while cond body (n + 1) e = cf_outcome.done e [] :=
by simp [exec_while, h]

-- Theorem 4: Single-step loop unrolling when guard holds
theorem while_step_done (cond : env → bool) (body : env → env × list ℕ)
  (n : ℕ) (e e' : env) (tr : list ℕ)
  (hc : cond e = tt)
  (hrec : exec_while cond body n (body e).1 = cf_outcome.done e' tr) :
  exec_while cond body (n + 1) e = cf_outcome.done e' ((body e).2 ++ tr) :=
begin
  simp [exec_while, hc, hrec]
end

-- Theorem 5: Fuel monotonicity — once a while loop terminates with `done`,
-- adding arbitrary extra fuel k never alters the final environment or trace.
theorem while_fuel_monotone_done (cond : env → bool) (body : env → env × list ℕ) :
  ∀ (n k : ℕ) (e e' : env) (tr : list ℕ),
    exec_while cond body n e = cf_outcome.done e' tr →
    exec_while cond body (n + k) e = cf_outcome.done e' tr
| 0 k e e' tr h := by cases h
| (n + 1) k e e' tr h :=
  begin
    have hadd : n + 1 + k = (n + k) + 1 := by rw [nat.add_assoc, nat.add_comm 1 k, ← nat.add_assoc],
    rw hadd,
    cases hc : cond e,
    { simp [exec_while, hc] at h ⊢, exact h },
    { simp [exec_while, hc] at h ⊢,
      cases hsub : exec_while cond body n (body e).1 with e1 tr1 tr1,
      { rw hsub at h,
        have ih := while_fuel_monotone_done n k (body e).1 e1 tr1 hsub,
        rw ih,
        exact h },
      { rw hsub at h, cases h } }
  end

#print axioms branch_true
#print axioms branch_false
#print axioms while_exit_immediate
#print axioms while_step_done
#print axioms while_fuel_monotone_done

end LisanControlFlow
