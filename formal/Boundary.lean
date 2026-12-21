-- Lean 3.51.1, core only. A value-level obstruction, not a timing model.
namespace HardwareBoundary

def modulus : ℕ := nat.succ 4294967295
def word (x : ℕ) := x % modulus
def add32 (a b : ℕ) := word (word a + word b)

lemma reduce_right (a b m : ℕ) : (a + b % m) % m = (a+b) % m :=
calc
  (a + b % m) % m = (a + b % m + m * (b/m)) % m :
      (nat.add_mul_mod_self_left _ _ _).symm
  ... = (a+b) % m : by rw [nat.add_assoc, nat.mod_add_div]

theorem modular (a b : ℕ) : add32 a b = word (a+b) :=
begin
  unfold add32 word,
  rw [reduce_right, nat.add_comm, reduce_right, nat.add_comm]
end

theorem exact_iff (a b : ℕ) : add32 a b = a+b ↔ a+b < modulus :=
begin
  rw [modular],
  split,
  { intro h,
    have hm : 0 < modulus := nat.succ_pos _,
    have t := nat.mod_lt (a+b) hm,
    change word (a+b) < modulus at t,
    exact h ▸ t },
  exact λ h, nat.mod_eq_of_lt h
end

theorem no_unconditional_equivalence : ¬ ∀ a b : ℕ, add32 a b = a+b :=
begin
  intro h,
  have t := (exact_iff modulus 0).mp (h modulus 0),
  exact (nat.lt_irrefl modulus) t
end

-- Both operands are representable. Their sum is not.
theorem overflow (a b : ℕ) (h : a + b = modulus) : add32 a b ≠ a+b :=
begin
  intro eq,
  have t := (exact_iff a b).mp eq,
  rw [h] at t,
  exact (nat.lt_irrefl modulus) t
end

-- The real deployment must discharge the step obligation for its own states.
def iterate {α : Type} (f : α → α) : ℕ → α → α
| 0 s := s
| (n+1) s := iterate n (f s)

theorem compose_steps {S H : Type} (source : S → S) (retire : H → H)
  (R : S → H → Prop)
  (step : ∀ s h, R s h → R (source s) (retire h)) :
  ∀ n s h, R s h → R (iterate source n s) (iterate retire n h) :=
begin
  intro n, induction n with n ih,
  { exact λ s h r, r },
  { exact λ s h r, ih (source s) (retire h) (step s h r) }
end

#print axioms modular
#print axioms exact_iff
#print axioms no_unconditional_equivalence
#print axioms overflow
#print axioms compose_steps
end HardwareBoundary
