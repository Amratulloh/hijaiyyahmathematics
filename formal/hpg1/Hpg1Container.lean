-- Phase P8 / M05: Formal Specification & Proofs for HPG1 v2 Program Container
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Models exact mathematical properties of `rtl/scripts/build_container.py`:
--   1. CHECKSUM32 single-word tamper detection mod 2^32
--   2. Algebraic commutativity boundary (why position-sensitive SHA-256 is required)
--   3. 12-bit relocation carry-free preservation of opcode & register fields [31:12]
--   4. Exact relocated 12-bit immediate field [11:0]
--   5. 4-B' overlay call-depth <= 28 preserves >= 4 hardware RA_STACK supervisor slots

namespace Hpg1Container

def word32_mod : ℕ := 4294967296
def imm12_mod  : ℕ := 4096
def ra_depth   : ℕ := 32
def overlay_max_call_depth : ℕ := 28

lemma imm12_pos : 0 < imm12_mod := dec_trivial
lemma word32_pos : 0 < word32_mod := dec_trivial

lemma my_add_lt_add {x y u v : ℕ} (h1 : x < y) (h2 : u < v) : x + u < y + v :=
lt_trans (nat.add_lt_add_right h1 u) (nat.add_lt_add_left h2 y)

lemma my_sub_lt_of_lt_add {x y z : ℕ} (hge : y ≤ x) (hlt : x < y + z) : x - y < z :=
begin
  rw nat.add_comm y z at hlt,
  have h1 : x - y + y < z + y := by rw nat.sub_add_cancel hge; exact hlt,
  exact nat.lt_of_add_lt_add_right h1
end

lemma my_add_mod (p a m : ℕ) : (p + a) % m = (p % m + a % m) % m :=
begin
  have hp : p = p % m + m * (p / m) := (nat.mod_add_div p m).symm,
  have ha : a = a % m + m * (a / m) := (nat.mod_add_div a m).symm,
  have hsum : p + a = (p % m + a % m) + m * (p / m + a / m) := begin
    calc p + a
        = (p % m + m * (p / m)) + (a % m + m * (a / m)) : by rw [← hp, ← ha]
    ... = (p % m + a % m) + (m * (p / m) + m * (a / m)) : by simp [nat.add_assoc, nat.add_left_comm, nat.add_comm]
    ... = (p % m + a % m) + m * (p / m + a / m) : by rw nat.left_distrib
  end,
  rw [hsum, nat.add_mul_mod_self_left]
end

-- Helper: modular cancellation on natural numbers
lemma add_mod_eq_imp_mod_eq (p a b m : ℕ) (hm : 0 < m)
  (h : (p + a) % m = (p + b) % m) : a % m = b % m :=
begin
  have ha : (p + a) % m = (p % m + a % m) % m := my_add_mod p a m,
  have hb : (p + b) % m = (p % m + b % m) % m := my_add_mod p b m,
  rw [ha, hb] at h,
  have h1 : a % m < m := nat.mod_lt a hm,
  have h2 : b % m < m := nat.mod_lt b hm,
  have h3 : p % m < m := nat.mod_lt p hm,
  by_cases c1 : p % m + a % m < m,
  { by_cases c2 : p % m + b % m < m,
    { rw [nat.mod_eq_of_lt c1, nat.mod_eq_of_lt c2] at h,
      exact nat.add_left_cancel h },
    { have ge2 : m ≤ p % m + b % m := le_of_not_gt c2,
      have lt2 : p % m + b % m - m < m := begin
        have : p % m + b % m < m + m := my_add_lt_add h3 h2,
        exact my_sub_lt_of_lt_add ge2 this
      end,
      have m2 : (p % m + b % m) % m = p % m + b % m - m := begin
        rw [nat.mod_eq_sub_mod ge2, nat.mod_eq_of_lt lt2]
      end,
      rw [nat.mod_eq_of_lt c1, m2] at h,
      have hsub : p % m + b % m - m < p % m := begin
        have hlt : p % m + b % m < p % m + m := nat.add_lt_add_left h2 (p % m),
        have hlt' : p % m + b % m < m + p % m := by rw nat.add_comm m (p % m); exact hlt,
        exact my_sub_lt_of_lt_add ge2 hlt'
      end,
      have hge : p % m ≤ p % m + a % m := nat.le_add_right _ _,
      rw h at hge,
      exact absurd hge (not_le_of_gt hsub) } },
  { by_cases c2 : p % m + b % m < m,
    { have ge1 : m ≤ p % m + a % m := le_of_not_gt c1,
      have lt1 : p % m + a % m - m < m := begin
        have : p % m + a % m < m + m := my_add_lt_add h3 h1,
        exact my_sub_lt_of_lt_add ge1 this
      end,
      have m1 : (p % m + a % m) % m = p % m + a % m - m := begin
        rw [nat.mod_eq_sub_mod ge1, nat.mod_eq_of_lt lt1]
      end,
      rw [m1, nat.mod_eq_of_lt c2] at h,
      have hsub : p % m + a % m - m < p % m := begin
        have hlt : p % m + a % m < p % m + m := nat.add_lt_add_left h1 (p % m),
        have hlt' : p % m + a % m < m + p % m := by rw nat.add_comm m (p % m); exact hlt,
        exact my_sub_lt_of_lt_add ge1 hlt'
      end,
      have hge : p % m ≤ p % m + b % m := nat.le_add_right _ _,
      rw ← h at hge,
      exact absurd hge (not_le_of_gt hsub) },
    { have ge1 : m ≤ p % m + a % m := le_of_not_gt c1,
      have ge2 : m ≤ p % m + b % m := le_of_not_gt c2,
      have lt1 : p % m + a % m - m < m :=
        my_sub_lt_of_lt_add ge1 (my_add_lt_add h3 h1),
      have lt2 : p % m + b % m - m < m :=
        my_sub_lt_of_lt_add ge2 (my_add_lt_add h3 h2),
      rw [nat.mod_eq_sub_mod ge1, nat.mod_eq_of_lt lt1,
          nat.mod_eq_sub_mod ge2, nat.mod_eq_of_lt lt2] at h,
      have eq_sum : p % m + a % m = p % m + b % m := begin
        have e1 : p % m + a % m - m + m = p % m + a % m := nat.sub_add_cancel ge1,
        have e2 : p % m + b % m - m + m = p % m + b % m := nat.sub_add_cancel ge2,
        rw [← e1, ← e2, h]
      end,
      exact nat.add_left_cancel eq_sum } }
end

-- Theorem 1: CHECKSUM32 strictly detects ANY single-word 32-bit corruption
theorem checksum32_single_word_tamper (pre w w' suf : ℕ)
  (hne : w % word32_mod ≠ w' % word32_mod) :
  (pre + w + suf) % word32_mod ≠ (pre + w' + suf) % word32_mod :=
begin
  intro heq,
  have hre1 : pre + w + suf = (pre + suf) + w := by rw [nat.add_assoc, nat.add_comm w suf, ← nat.add_assoc],
  have hre2 : pre + w' + suf = (pre + suf) + w' := by rw [nat.add_assoc, nat.add_comm w' suf, ← nat.add_assoc],
  rw [hre1, hre2] at heq,
  exact hne (add_mod_eq_imp_mod_eq (pre + suf) w w' word32_mod word32_pos heq)
end

-- Theorem 2: Explicit algebraic boundary — additive CHECKSUM32 is invariant under word swaps
-- (mathematically justifying position-sensitive container_sha256 in build_container.py)
theorem checksum32_swap_collision (pre a b suf : ℕ) :
  (pre + a + b + suf) % word32_mod = (pre + b + a + suf) % word32_mod :=
begin
  have h : pre + a + b = pre + b + a := by rw [nat.add_assoc, nat.add_comm a b, ← nat.add_assoc],
  rw h
end

-- Theorem 3: Under the 12-bit immediate guard, relocation preserves upper 20 bits [31:12]
-- (opcode [31:24], dst [23:20], s1 [19:16], s2 [15:12] are untouched)
theorem reloc_preserves_upper20 (w load_addr : ℕ)
  (hguard : w % imm12_mod + load_addr < imm12_mod) :
  (w + load_addr) / imm12_mod = w / imm12_mod :=
begin
  have hdecomp : w = w % imm12_mod + imm12_mod * (w / imm12_mod) := (nat.mod_add_div w imm12_mod).symm,
  have hrw : w + load_addr = (w % imm12_mod + load_addr) + imm12_mod * (w / imm12_mod) := begin
    calc w + load_addr
        = (w % imm12_mod + imm12_mod * (w / imm12_mod)) + load_addr : by rw ← hdecomp
    ... = w % imm12_mod + (imm12_mod * (w / imm12_mod) + load_addr) : by rw nat.add_assoc
    ... = w % imm12_mod + (load_addr + imm12_mod * (w / imm12_mod)) : by rw nat.add_comm (imm12_mod * (w / imm12_mod)) load_addr
    ... = (w % imm12_mod + load_addr) + imm12_mod * (w / imm12_mod) : by rw nat.add_assoc
  end,
  rw [hrw, nat.add_mul_div_left _ _ imm12_pos, nat.div_eq_of_lt hguard, nat.zero_add]
end

-- Theorem 4: Under the 12-bit immediate guard, relocated [11:0] equals (w % 4096) + load_addr
theorem reloc_imm12_exact (w load_addr : ℕ)
  (hguard : w % imm12_mod + load_addr < imm12_mod) :
  (w + load_addr) % imm12_mod = w % imm12_mod + load_addr :=
begin
  have hdecomp : w = w % imm12_mod + imm12_mod * (w / imm12_mod) := (nat.mod_add_div w imm12_mod).symm,
  have hrw : w + load_addr = (w % imm12_mod + load_addr) + imm12_mod * (w / imm12_mod) := begin
    calc w + load_addr
        = (w % imm12_mod + imm12_mod * (w / imm12_mod)) + load_addr : by rw ← hdecomp
    ... = w % imm12_mod + (imm12_mod * (w / imm12_mod) + load_addr) : by rw nat.add_assoc
    ... = w % imm12_mod + (load_addr + imm12_mod * (w / imm12_mod)) : by rw nat.add_comm (imm12_mod * (w / imm12_mod)) load_addr
    ... = (w % imm12_mod + load_addr) + imm12_mod * (w / imm12_mod) : by rw nat.add_assoc
  end,
  rw [hrw, nat.add_mul_mod_self_left, nat.mod_eq_of_lt hguard]
end

-- Theorem 5: 4-B' overlay call-depth limit (28) reserves >= 4 slots on 32-entry hardware RA_STACK
theorem overlay_call_depth_reserves_supervisor_margin (d : ℕ)
  (hd : d < overlay_max_call_depth) :
  d + 1 + 4 ≤ ra_depth :=
begin
  have h1 : d + 1 ≤ overlay_max_call_depth := nat.succ_le_of_lt hd,
  exact nat.add_le_add_right h1 4
end

#print axioms checksum32_single_word_tamper
#print axioms checksum32_swap_collision
#print axioms reloc_preserves_upper20
#print axioms reloc_imm12_exact
#print axioms overlay_call_depth_reserves_supervisor_margin

end Hpg1Container
