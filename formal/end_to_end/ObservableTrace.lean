-- Phase P10: Observable Execution Trace Definition
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace EndToEndTrace

inductive obs_event
| print_word : ℕ → obs_event
| uart_byte  : ℕ → obs_event
| fault_halt : ℕ → obs_event
| clean_halt : ℕ → obs_event

def obs_trace := list obs_event

def behavior := obs_trace → Prop

def refines (impl spec : behavior) : Prop :=
∀ t, impl t → spec t

theorem refines_refl (b : behavior) : refines b b :=
λ t h, h

theorem refines_trans {a b c : behavior} (hab : refines a b) (hbc : refines b c) :
  refines a c :=
λ t h, hbc t (hab t h)

-- Deterministic singleton behaviors: trace refinement collapses to exact equality
theorem det_refinement_eq (t_impl t_spec : obs_trace)
  (h : refines (λ t, t = t_impl) (λ t, t = t_spec)) :
  t_impl = t_spec :=
h t_impl rfl

#print axioms refines_refl
#print axioms refines_trans
#print axioms det_refinement_eq

end EndToEndTrace
