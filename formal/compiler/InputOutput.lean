-- Phase P8: Observable Input/Output Trace Algebra
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace LisanIO

inductive io_event
| print_u32 : ℕ → io_event
| uart_tx   : ℕ → io_event
| uart_rx   : ℕ → io_event
| fault     : ℕ → io_event
| halt      : ℕ → io_event

def trace := list io_event

def trace_refines (impl spec : trace → Prop) : Prop :=
∀ t, impl t → spec t

-- Deterministic equality is a special case of mutual trace refinement
theorem det_eq_implies_refines (t_impl t_spec : trace) (h : t_impl = t_spec) :
  trace_refines (λ t, t = t_impl) (λ t, t = t_spec) :=
begin
  intros t ht,
  rw [ht, h]
end

theorem trace_refines_refl (spec : trace → Prop) : trace_refines spec spec :=
λ t h, h

theorem trace_refines_trans (a b c : trace → Prop)
  (hab : trace_refines a b) (hbc : trace_refines b c) :
  trace_refines a c :=
λ t h, hbc t (hab t h)

#print axioms det_eq_implies_refines
#print axioms trace_refines_refl
#print axioms trace_refines_trans

end LisanIO
