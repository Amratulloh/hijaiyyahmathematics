-- Phase P8: Memory Region Partitioning & Non-Aliasing Proofs
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Exact RAM layout from src/hijaiyyah/lisan/compiler.py (4,096-word Data RAM).

namespace LisanMemory

-- Fixed memory layout constants (decimal equivalents of hex map in compiler.py)
def ADDR_STATIC_START     : ℕ := 64    -- 0x040
def ADDR_STATIC_END       : ℕ := 1023  -- 0x3FF
def ADDR_CALL_STACK_START : ℕ := 1024  -- 0x400
def ADDR_CALL_STACK_END   : ℕ := 1791  -- 0x6FF
def ADDR_EVAL_STACK_START : ℕ := 1792  -- 0x700
def ADDR_EVAL_STACK_END   : ℕ := 2047  -- 0x7FF
def ADDR_USER_STACK_START : ℕ := 2048  -- 0x800
def ADDR_USER_STACK_END   : ℕ := 2303  -- 0x8FF
def ADDR_HEAP_START       : ℕ := 2304  -- 0x900
def ADDR_HEAP_END         : ℕ := 3839  -- 0xEFF
def ADDR_MMIO_START       : ℕ := 4064  -- 0xFE0

def in_range (lo hi a : ℕ) : Prop := lo ≤ a ∧ a ≤ hi

def in_static     (a : ℕ) : Prop := in_range ADDR_STATIC_START ADDR_STATIC_END a
def in_call_stack (a : ℕ) : Prop := in_range ADDR_CALL_STACK_START ADDR_CALL_STACK_END a
def in_eval_stack (a : ℕ) : Prop := in_range ADDR_EVAL_STACK_START ADDR_EVAL_STACK_END a
def in_user_stack (a : ℕ) : Prop := in_range ADDR_USER_STACK_START ADDR_USER_STACK_END a
def in_heap       (a : ℕ) : Prop := in_range ADDR_HEAP_START ADDR_HEAP_END a

-- Memory model
def ram := ℕ → ℕ
def write_ram (m : ram) (a v : ℕ) : ram := λ x, if x = a then v else m x

theorem static_disjoint_eval (a : ℕ) (h1 : in_static a) (h2 : in_eval_stack a) : false :=
begin
  have hle : 1792 ≤ 1023 := le_trans h2.1 h1.2,
  have hno : ¬ (1792 ≤ 1023) := dec_trivial,
  exact hno hle
end

theorem call_disjoint_eval (a : ℕ) (h1 : in_call_stack a) (h2 : in_eval_stack a) : false :=
begin
  have hle : 1792 ≤ 1791 := le_trans h2.1 h1.2,
  have hno : ¬ (1792 ≤ 1791) := dec_trivial,
  exact hno hle
end

theorem eval_disjoint_user (a : ℕ) (h1 : in_eval_stack a) (h2 : in_user_stack a) : false :=
begin
  have hle : 2048 ≤ 2047 := le_trans h2.1 h1.2,
  have hno : ¬ (2048 ≤ 2047) := dec_trivial,
  exact hno hle
end

theorem user_disjoint_heap (a : ℕ) (h1 : in_user_stack a) (h2 : in_heap a) : false :=
begin
  have hle : 2304 ≤ 2303 := le_trans h2.1 h1.2,
  have hno : ¬ (2304 ≤ 2303) := dec_trivial,
  exact hno hle
end

theorem heap_below_mmio (a : ℕ) (h : in_heap a) : a < ADDR_MMIO_START :=
begin
  have hlt : 3839 < 4064 := dec_trivial,
  exact lt_of_le_of_lt h.2 hlt
end

-- Frame theorem: writing to EVAL_STACK never corrupts STATIC variables
theorem eval_write_preserves_static (m : ram) (p s v : ℕ)
  (hp : in_eval_stack p) (hs : in_static s) :
  write_ram m p v s = m s :=
begin
  unfold write_ram,
  have hne : s ≠ p := λ heq, static_disjoint_eval s hs (heq.symm ▸ hp),
  simp [hne]
end

#print axioms static_disjoint_eval
#print axioms call_disjoint_eval
#print axioms eval_disjoint_user
#print axioms user_disjoint_heap
#print axioms heap_below_mmio
#print axioms eval_write_preserves_static

end LisanMemory
