-- Lean 3.51.1. Observable machine state at expression boundaries.
namespace LisanArithmetic
def wrap (x : ℕ) := x % 4294967296
inductive op
| plus | minus
def apply32 : op → ℕ → ℕ → ℕ
| op.plus a b := wrap (a+b)
| op.minus a b := wrap (a+4294967296-b)

inductive expr
| literal : ℕ → expr
| bin : op → expr → expr → expr
open expr
def eval : expr → ℕ
| (literal n) := wrap n
| (bin o l r) := apply32 o (eval l) (eval r)

-- Macro instructions. The stack models only live expression slots.
-- load = MOVI/SHLI/ORI; save = STORE/ADDI; combine = MOV/ADDI/LOAD/ALU.
inductive instr
| load : ℕ → instr
| save : instr
| combine : op → instr
| emit : instr
open instr

-- R1, saved operands, PRINT events. Underflow is an explicit failure.
def run : list instr → ℕ → list ℕ → option (ℕ × list ℕ × list ℕ)
| [] a s := some (a, s, [])
| (load n :: k) a s := run k (wrap n) s
| (save :: k) a s := run k a (a::s)
| (combine o :: k) a [] := none
| (combine o :: k) a (b::s) := run k (apply32 o b a) s
| (emit :: k) a s :=
  option.map (λ p : ℕ × list ℕ × list ℕ, (p.1,p.2.1,a::p.2.2)) (run k a s)

def gen : expr → list instr → list instr
| (literal n) k := load n :: k
| (bin o l r) k := gen l (save :: gen r (combine o :: k))

theorem expression (e : expr) : ∀ k a s, run (gen e k) a s = run k (eval e) s :=
begin
  induction e with n o l r hl hr,
  { intros, refl },
  { intros k a s,
    rw [gen, hl, run, hr, run, eval] }
end

def program : list expr → list instr
| [] := []
| (e::es) := gen e (emit :: program es)

def last_reg : list expr → ℕ → ℕ
| [] a := a
| (e::es) _ := last_reg es (eval e)

theorem trace (es : list expr) : ∀ a s,
  run (program es) a s = some (last_reg es a, s, es.map eval) :=
begin
  induction es with e es ih,
  { intros, refl },
  { intros a s,
    rw [program, expression, run, ih], refl }
end


-- Lower to the instruction patterns used by the arithmetic backend.
-- sp is R15. RAM is word indexed. This mathematical store has no aliasing.
inductive micro
| set1 : ℕ → micro
| store1 | inc15 | mov41 | dec15 | read3
| alu : op → micro
| print1
open micro

def lower : list instr → list micro
| [] := []
| (load n :: k) := set1 n :: lower k
| (save :: k) := store1 :: inc15 :: lower k
| (combine o :: k) := mov41 :: dec15 :: read3 :: alu o :: lower k
| (emit :: k) := print1 :: lower k

def mem := ℕ → ℕ
def write (m : mem) (p a : ℕ) : mem := λ i, if i = p then a else m i

-- Inputs are R1, R3, R4, R15 and RAM. Observe final R1, R15 and PRINT words.
def exec : list micro → ℕ → ℕ → ℕ → ℕ → mem → ℕ × ℕ × list ℕ
| [] a b c p m := (a,p,[])
| (set1 n :: k) a b c p m := exec k (wrap n) b c p m
| (store1 :: k) a b c p m := exec k a b c p (write m p a)
| (inc15 :: k) a b c p m := exec k a b c (p+1) m
| (mov41 :: k) a b c p m := exec k a b a p m
| (dec15 :: k) a b c p m := exec k a b c (nat.pred p) m
| (read3 :: k) a b c p m := exec k a (m p) c p m
| (alu o :: k) a b c p m := exec k (apply32 o b c) b c p m
| (print1 :: k) a b c p m :=
    let out := exec k a b c p m in (out.1,out.2.1,a::out.2.2)

-- Slots start at base. The head of the stack occupies its highest live address.
def resident (base : ℕ) (m : mem) : list ℕ → Prop
| [] := true
| (a::s) := m (base + s.length) = a ∧ resident s

lemma frame (base : ℕ) (m : mem) (a : ℕ) (s : list ℕ) :
  ∀ p, base + s.length ≤ p → resident base m s → resident base (write m p a) s :=
begin
  induction s with x xs ih,
  { intros, trivial },
  { intros p hp hr,
    have lt : base + xs.length < p := hp,
    exact ⟨by simp [write, ne_of_lt lt]; exact hr.1, ih p (le_of_lt lt) hr.2⟩ }
end

theorem refine (k : list instr) (base : ℕ) :
  ∀ a b c m s v t events,
  resident base m s → run k a s = some (v,t,events) →
  exec (lower k) a b c (base+s.length) m = (v,base+t.length,events) :=
begin
  induction k with i k ih,
  { intros a b c m s v t events hr h, rw [run] at h, cases h, refl },
  intros a b c m s v t events hr h,
  cases i with n o,
  { rw [lower, exec], exact ih _ _ _ _ _ _ _ _ hr h },
  { rw [lower, exec, exec],
    have rs : resident base (write m (base+s.length) a) (a::s) :=
      ⟨by simp [write], frame base m a s _ (le_refl _) hr⟩,
    exact ih _ _ _ _ _ _ _ _ rs h },
  { cases s with x xs,
    { cases h },
    { rw [lower, exec, exec, exec, exec],
      change exec (lower k) (apply32 o (m (base+xs.length)) a)
        (m (base+xs.length)) a (base+xs.length) m = _,
      rw [hr.1], exact ih _ _ _ _ _ _ _ _ hr.2 h } },
  { rw [run] at h,
    cases hk : run k a s with out,
    { rw [hk] at h, cases h },
    { cases out with w rest, cases rest with ys log,
      rw [hk] at h, cases h,
      rw [lower, exec, ih a b c m s v t log hr hk] } }
end

theorem register_trace (es : list expr) (a b c base : ℕ) (m : mem) :
    exec (lower (program es)) a b c base m = (last_reg es a,base,es.map eval) :=
refine (program es) base a b c m [] _ [] _ trivial (trace es a [])

-- Static stack discipline. The actual expression buffer is [1792,2048).
def fits : ℕ → expr → Prop
| n (literal _) := true
| 0 (bin _ _ _) := false
| (n+1) (bin _ l r) := fits n l ∧ fits n r

def safe (base limit : ℕ) : list micro → ℕ → Prop
| [] p := p = base
| (store1 :: k) p := base ≤ p ∧ p < limit ∧ safe k p
| (inc15 :: k) p := p < limit ∧ safe k (p+1)
| (dec15 :: k) p := base < p ∧ safe k (nat.pred p)
| (read3 :: k) p := base ≤ p ∧ p < limit ∧ safe k p
| (set1 _ :: k) p := safe k p
| (mov41 :: k) p := safe k p
| (alu _ :: k) p := safe k p
| (print1 :: k) p := safe k p

theorem safe_expr (base limit : ℕ) (e : expr) :
  ∀ n p k, fits n e → base ≤ p → p+n ≤ limit →
    safe base limit (lower k) p → safe base limit (lower (gen e k)) p :=
begin
  induction e with x o l r hl hr,
  { intros n p k h hb hp hk, exact hk },
  intros n p k h hb hp hk,
  cases n with n,
  { cases h },
  have hi : p < limit := lt_of_le_of_lt (nat.le_add_right p n) hp,
  rw [gen],
  apply hl n p _ h.1 hb (le_trans (nat.le_succ _) hp),
  rw [lower, safe, safe],
  refine ⟨hb,hi,hi,_⟩,
  have he : p+1+n ≤ limit := by rw [nat.add_assoc,nat.add_comm 1]; exact hp,
  apply hr n (p+1) _ h.2 (le_trans hb (nat.le_succ p)) he,
  rw [lower, safe, safe, safe, safe],
  exact ⟨nat.lt_succ_of_le hb,hb,hi,hk⟩
end

theorem stack_safe (es : list expr) (h : ∀ e ∈ es, fits 64 e) :
  safe 1792 2048 (lower (program es)) 1792 :=
begin
  induction es with e es ih,
  { exact rfl },
  rw [program],
  apply safe_expr 1792 2048 e 64 1792 _ (h e (by simp)) (le_refl _) _,
  { exact ih (λ x hx, h x (list.mem_cons_of_mem _ hx)) },
  { exact dec_trivial }
end

#print axioms stack_safe
#print axioms expression
#print axioms trace
#print axioms refine
#print axioms register_trace
end LisanArithmetic
