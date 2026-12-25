-- Phase P8: Well-Formedness Conditions & Resource Bounds for LISAN Programs
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace LisanWellFormed

def MAX_EVAL_DEPTH : ℕ := 256   -- 0x700..0x7FF
def MAX_CALL_WORDS : ℕ := 768   -- 0x400..0x6FF
def MAX_IMEM_WORDS : ℕ := 4096

inductive aexpr
| lit : ℕ → aexpr
| var : ℕ → aexpr
| bin : ℕ → aexpr → aexpr → aexpr

def stack_depth : aexpr → ℕ
| (aexpr.lit _)     := 0
| (aexpr.var _)     := 0
| (aexpr.bin _ l r) := max (stack_depth l) (1 + stack_depth r)

def vars_bounded (bound : ℕ) : aexpr → Prop
| (aexpr.lit _)     := true
| (aexpr.var x)     := x < bound
| (aexpr.bin _ l r) := vars_bounded l ∧ vars_bounded r

def well_formed_expr (var_limit : ℕ) (e : aexpr) : Prop :=
vars_bounded var_limit e ∧ stack_depth e < MAX_EVAL_DEPTH

theorem lit_well_formed (limit n : ℕ) : well_formed_expr limit (aexpr.lit n) :=
⟨trivial, (dec_trivial : 0 < 256)⟩

theorem var_well_formed (limit x : ℕ) (hx : x < limit) : well_formed_expr limit (aexpr.var x) :=
⟨hx, (dec_trivial : 0 < 256)⟩

theorem stack_depth_bin_left (op : ℕ) (l r : aexpr) :
  stack_depth l ≤ stack_depth (aexpr.bin op l r) :=
le_max_left _ _

theorem stack_depth_bin_right (op : ℕ) (l r : aexpr) :
  1 + stack_depth r ≤ stack_depth (aexpr.bin op l r) :=
le_max_right _ _

#print axioms lit_well_formed
#print axioms var_well_formed
#print axioms stack_depth_bin_left
#print axioms stack_depth_bin_right

end LisanWellFormed
