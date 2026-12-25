-- Phase P8: Extended Expression Backend Correctness (+, -, *, variables, emit)
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Extends historical formal/Arithmetic.lean with multiplication and variable loads.

namespace LisanExpressions

def wrap (x : ℕ) : ℕ := x % 4294967296

inductive eop
| plus | minus | times

def apply32 : eop → ℕ → ℕ → ℕ
| eop.plus  a b := wrap (a + b)
| eop.minus a b := wrap (a + 4294967296 - b)
| eop.times a b := wrap (a * b)

inductive expr
| lit : ℕ → expr
| var : ℕ → expr
| bin : eop → expr → expr → expr

def eval (env : ℕ → ℕ) : expr → ℕ
| (expr.lit n)     := wrap n
| (expr.var x)     := wrap (env x)
| (expr.bin o l r) := apply32 o (eval l) (eval r)

inductive instr
| load_imm : ℕ → instr
| load_var : ℕ → instr
| push_r1  : instr
| combine  : eop → instr
| emit_r1  : instr

def run (env : ℕ → ℕ) : list instr → ℕ → list ℕ → option (ℕ × list ℕ × list ℕ)
| [] a s := some (a, s, [])
| (instr.load_imm n :: k) a s := run k (wrap n) s
| (instr.load_var x :: k) a s := run k (wrap (env x)) s
| (instr.push_r1 :: k) a s := run k a (a :: s)
| (instr.combine _ :: k) a [] := none
| (instr.combine o :: k) a (b :: s) := run k (apply32 o b a) s
| (instr.emit_r1 :: k) a s :=
    option.map (λ p : ℕ × list ℕ × list ℕ, (p.1, p.2.1, a :: p.2.2)) (run k a s)

def compile_expr : expr → list instr → list instr
| (expr.lit n)     k := instr.load_imm n :: k
| (expr.var x)     k := instr.load_var x :: k
| (expr.bin o l r) k := compile_expr l (instr.push_r1 :: compile_expr r (instr.combine o :: k))

theorem expr_correct (env : ℕ → ℕ) (e : expr) :
  ∀ k a s, run env (compile_expr e k) a s = run env k (eval env e) s :=
begin
  induction e with n x o l r hl hr,
  { intros k a s, refl },
  { intros k a s, refl },
  { intros k a s,
    rw [compile_expr, hl, run, hr, run, eval] }
end

#print axioms expr_correct

end LisanExpressions
