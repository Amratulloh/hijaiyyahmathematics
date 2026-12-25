-- Phase P5: Algebraic Proof of rtl/hcpu_mul.v (USE_DSP=0) 32-bit Shift-Add Multiplier
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Proves that the 32-bit partial-product shift-add tree equals (a * b) mod 2^32
-- for ALL natural numbers a, b, complementing SAT/EQY hardware equivalence.

namespace HcpuMulFormal

def pow2 : ℕ → ℕ
| 0       := 1
| (k + 1) := 2 * pow2 k

-- Exact model of rtl/hcpu_mul.v partial-product sum:
--   sum_{i=0}^{k-1} (if bit i of b is 1 then a * 2^i else 0)
def shift_add (a b : ℕ) : ℕ → ℕ
| 0       := 0
| (k + 1) := shift_add k + (if (b / pow2 k) % 2 = 1 then a * pow2 k else 0)

lemma pow2_pos (k : ℕ) : 0 < pow2 k :=
begin
  induction k with k ih,
  { exact nat.zero_lt_one },
  { unfold pow2,
    have h2 : 0 < 2 := dec_trivial,
    exact nat.mul_pos h2 ih }
end

lemma bit_val_eq (n : ℕ) : (if n % 2 = 1 then 1 else 0) = n % 2 :=
begin
  have hlt : n % 2 < 2 := nat.mod_lt n (dec_trivial : 0 < 2),
  cases h : n % 2 with m,
  { exact if_neg (dec_trivial : 0 ≠ 1) },
  { cases m with m2,
    { exact if_pos rfl },
    { rw h at hlt,
      have hno : ¬ (nat.succ (nat.succ m2) < 2) :=
        not_lt_of_ge (nat.succ_le_succ (nat.succ_le_succ (nat.zero_le m2))),
      exact absurd hlt hno } }
end

lemma mod_pow2_succ (b k : ℕ) :
  b % pow2 (k + 1) = b % pow2 k + pow2 k * ((b / pow2 k) % 2) :=
begin
  unfold pow2,
  rw nat.mul_comm 2 (pow2 k),
  have hp : 0 < pow2 k := pow2_pos k,
  have h1 := nat.mod_add_div b (pow2 k),
  have h2 := nat.mod_add_div (b / pow2 k) 2,
  have hdecomp : b = b % pow2 k + pow2 k * ((b / pow2 k) % 2) + (pow2 k * 2) * (b / pow2 k / 2),
  { calc b = b % pow2 k + pow2 k * (b / pow2 k) : h1.symm
       ... = b % pow2 k + pow2 k * ((b / pow2 k) % 2 + 2 * (b / pow2 k / 2)) : by rw h2
       ... = b % pow2 k + (pow2 k * ((b / pow2 k) % 2) + pow2 k * (2 * (b / pow2 k / 2))) : by rw nat.left_distrib
       ... = b % pow2 k + pow2 k * ((b / pow2 k) % 2) + (pow2 k * 2) * (b / pow2 k / 2) : by rw [nat.add_assoc, nat.mul_assoc] },
  have hbound : b % pow2 k + pow2 k * ((b / pow2 k) % 2) < pow2 k * 2,
  { have hm1 : b % pow2 k < pow2 k := nat.mod_lt b hp,
    have hm2 : (b / pow2 k) % 2 < 2 := nat.mod_lt _ (dec_trivial : 0 < 2),
    have hm2' : (b / pow2 k) % 2 + 1 ≤ 2 := hm2,
    have hmul : pow2 k * ((b / pow2 k) % 2) + pow2 k ≤ pow2 k * 2,
    { calc pow2 k * ((b / pow2 k) % 2) + pow2 k
          = pow2 k * ((b / pow2 k) % 2) + pow2 k * 1 : by rw nat.mul_one
      ... = pow2 k * ((b / pow2 k) % 2 + 1) : (nat.left_distrib _ _ _).symm
      ... ≤ pow2 k * 2 : nat.mul_le_mul_left _ hm2' },
    exact lt_of_lt_of_le (by { rw nat.add_comm, exact nat.add_lt_add_left hm1 _ }) hmul },
  calc b % (pow2 k * 2)
      = (b % pow2 k + pow2 k * ((b / pow2 k) % 2) + (pow2 k * 2) * (b / pow2 k / 2)) % (pow2 k * 2) : by rw ← hdecomp
  ... = (b % pow2 k + pow2 k * ((b / pow2 k) % 2)) % (pow2 k * 2) : nat.add_mul_mod_self_left _ _ _
  ... = b % pow2 k + pow2 k * ((b / pow2 k) % 2) : nat.mod_eq_of_lt hbound
end

-- Main inductive theorem: k-bit shift-add computes exact a * (b mod 2^k)
theorem shift_add_eq_mul_mod (a b : ℕ) : ∀ k, shift_add a b k = a * (b % pow2 k)
| 0 := by { unfold shift_add pow2, rw [nat.mod_one, nat.mul_zero] }
| (k + 1) :=
begin
  unfold shift_add,
  rw [shift_add_eq_mul_mod k, mod_pow2_succ b k, nat.left_distrib],
  congr,
  have hlt : (b / pow2 k) % 2 < 2 := nat.mod_lt _ (dec_trivial : 0 < 2),
  cases hb : (b / pow2 k) % 2 with m,
  { rw [if_neg (dec_trivial : 0 ≠ 1), nat.mul_zero, nat.mul_zero] },
  { cases m with m2,
    { rw [if_pos rfl, nat.mul_one] },
    { rw hb at hlt,
      have hno : ¬ (nat.succ (nat.succ m2) < 2) :=
        not_lt_of_ge (nat.succ_le_succ (nat.succ_le_succ (nat.zero_le m2))),
      exact absurd hlt hno } }
end

-- Exact 32-bit hardware corollary: (shift_add a b 32) mod 2^32 = (a * b) mod 2^32
theorem hcpu_mul_32_exact (a b : ℕ) :
  shift_add a b 32 % pow2 32 = (a * b) % pow2 32 :=
begin
  rw shift_add_eq_mul_mod a b 32,
  have hdiv := nat.mod_add_div b (pow2 32),
  have heq : a * b = a * (b % pow2 32) + pow2 32 * (a * (b / pow2 32)),
  { calc a * b
        = a * (b % pow2 32 + pow2 32 * (b / pow2 32)) : by rw hdiv
    ... = a * (b % pow2 32) + a * (pow2 32 * (b / pow2 32)) : nat.left_distrib _ _ _
    ... = a * (b % pow2 32) + (a * pow2 32) * (b / pow2 32) : by rw nat.mul_assoc
    ... = a * (b % pow2 32) + (pow2 32 * a) * (b / pow2 32) : by rw nat.mul_comm a (pow2 32)
    ... = a * (b % pow2 32) + pow2 32 * (a * (b / pow2 32)) : by rw nat.mul_assoc },
  calc (a * (b % pow2 32)) % pow2 32
      = (a * (b % pow2 32) + pow2 32 * (a * (b / pow2 32))) % pow2 32 : (nat.add_mul_mod_self_left _ _ _).symm
  ... = (a * b) % pow2 32 : by rw ← heq
end

#print axioms shift_add_eq_mul_mod
#print axioms hcpu_mul_32_exact

end HcpuMulFormal
