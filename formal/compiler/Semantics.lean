-- Phase P8: Formal Operational Semantics of LISAN (Hardware 32-bit & Unbounded Boundary)
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Preserves strict separation between unbounded N and 32-bit wrap-around hardware arithmetic.

namespace LisanSemantics

def modulus32 : ℕ := nat.succ 4294967295
def wrap32 (x : ℕ) : ℕ := x % modulus32

def add32 (a b : ℕ) : ℕ := wrap32 (wrap32 a + wrap32 b)
def sub32 (a b : ℕ) : ℕ := wrap32 (wrap32 a + (modulus32 - wrap32 b))
def mul32 (a b : ℕ) : ℕ := wrap32 (wrap32 a * wrap32 b)

inductive outcome (α : Type)
| ok : α → list ℕ → outcome
| fault : ℕ → list ℕ → outcome   -- explicit error code (e.g. DIV_ZERO=1, STACK_UNDERFLOW=2)

-- Memory and environment models
def env := ℕ → ℕ
def upd_env (e : env) (x v : ℕ) : env := λ y, if y = x then v else e y

theorem upd_env_same (e : env) (x v : ℕ) : upd_env e x v x = v :=
by simp [upd_env]

theorem upd_env_other (e : env) (x y v : ℕ) (h : y ≠ x) : upd_env e x v y = e y :=
by simp [upd_env, h]

theorem wrap32_lt (x : ℕ) : wrap32 x < modulus32 :=
nat.mod_lt x (nat.succ_pos _)

theorem wrap32_idemp (x : ℕ) : wrap32 (wrap32 x) = wrap32 x :=
nat.mod_eq_of_lt (wrap32_lt x)

theorem add32_exact_iff (a b : ℕ) (ha : a < modulus32) (hb : b < modulus32) :
  add32 a b = a + b ↔ a + b < modulus32 :=
begin
  unfold add32 wrap32,
  rw [nat.mod_eq_of_lt ha, nat.mod_eq_of_lt hb],
  split,
  { intro h, rw ← h, exact nat.mod_lt _ (nat.succ_pos _) },
  { intro h, exact nat.mod_eq_of_lt h }
end

theorem mul32_exact_iff (a b : ℕ) (ha : a < modulus32) (hb : b < modulus32) :
  mul32 a b = a * b ↔ a * b < modulus32 :=
begin
  unfold mul32 wrap32,
  rw [nat.mod_eq_of_lt ha, nat.mod_eq_of_lt hb],
  split,
  { intro h, rw ← h, exact nat.mod_lt _ (nat.succ_pos _) },
  { intro h, exact nat.mod_eq_of_lt h }
end

-- Unbounded arithmetic NEVER unconditionally equals 32-bit hardware arithmetic
theorem unbounded_neq_hardware32 : ¬ ∀ a b : ℕ, add32 a b = a + b :=
begin
  intro h,
  have h1 := h modulus32 0,
  unfold add32 wrap32 at h1,
  have hlt : (modulus32 % modulus32 + 0 % modulus32) % modulus32 < modulus32 :=
    nat.mod_lt _ (nat.succ_pos _),
  rw h1 at hlt,
  exact nat.lt_irrefl modulus32 hlt
end

#print axioms upd_env_same
#print axioms upd_env_other
#print axioms wrap32_lt
#print axioms wrap32_idemp
#print axioms add32_exact_iff
#print axioms mul32_exact_iff
#print axioms unbounded_neq_hardware32

end LisanSemantics
