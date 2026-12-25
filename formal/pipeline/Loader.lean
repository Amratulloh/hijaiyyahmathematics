-- Phase P9: UART Loader & HPG1 Program Initialization Correctness
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Mirrors rtl/programs/loader.hasm (base=64) & rtl/scripts/send_program.py.

namespace HcpuLoader

def LOADER_BASE : ℕ := 64
def MAX_WORDS   : ℕ := 4032   -- 4096 - 64

def imem := ℕ → ℕ

def load_words : list ℕ → ℕ → imem → imem
| [] _ m := m
| (w :: ws) addr m :=
    load_words ws (addr + 1) (λ a, if a = addr then w else m a)

-- Loaded words below `addr` are preserved by subsequent writes at `>= addr`
lemma load_words_preserves_below (ws : list ℕ) :
  ∀ addr target m, target < addr → load_words ws addr m target = m target :=
begin
  induction ws with w ws ih,
  { intros addr target m hlt, refl },
  { intros addr target m hlt,
    unfold load_words,
    rw ih (addr + 1) target _ (nat.lt_succ_of_lt hlt),
    have hne : target ≠ addr := ne_of_lt hlt,
    simp [hne] }
end

-- Every word placed at `addr` remains intact after the rest of the image is loaded
theorem loader_preserves_first_word (w : ℕ) (ws : list ℕ) (addr : ℕ) (m : imem) :
  load_words (w :: ws) addr m addr = w :=
begin
  unfold load_words,
  rw load_words_preserves_below ws (addr + 1) addr _ (nat.lt_succ_self addr),
  simp
end

-- Resident bootloader in 0..63 is NEVER overwritten when loading at base=64
theorem loader_preserves_bootloader (ws : list ℕ) (m : imem) (a : ℕ) (ha : a < LOADER_BASE) :
  load_words ws LOADER_BASE m a = m a :=
load_words_preserves_below ws LOADER_BASE a m ha

#print axioms load_words_preserves_below
#print axioms loader_preserves_first_word
#print axioms loader_preserves_bootloader

end HcpuLoader
