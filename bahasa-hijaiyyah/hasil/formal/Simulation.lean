-- Verified with Lean 3.51.1, core library only.
namespace Lisan
inductive ins
| stop
| inc0 (j : ℕ)
| inc1 (j : ℕ)
| test0 (z p : ℕ)
| test1 (z p : ℕ)

open ins
def prog := ℕ → ins
def memory := ℕ → ℕ
-- Reading a serialized table. Recursing on the address, not on the program.
def opcode : ins → ℕ
| stop := 0
| (inc0 _) := 1
| (inc1 _) := 1
| (test0 _ _) := 2
| (test1 _ _) := 2
def regno : ins → ℕ
| (inc1 _) := 1
| (test1 _ _) := 1
| _ := 0
def target : ins → ℕ
| stop := 0
| (inc0 j) := j
| (inc1 j) := j
| (test0 z _) := z
| (test1 z _) := z
def other : ins → ℕ
| (test0 _ p) := p
| (test1 _ p) := p
| _ := 0

def tape : ℕ → prog → ℕ
| 0 P := opcode (P 0)
| 1 P := regno (P 0)
| 2 P := target (P 0)
| 3 P := other (P 0)
| (n+4) P := tape n (λ i, P (i+1))
def image (P : prog) : memory := λ n, tape n P
structure row := (op r j k : ℕ)
def encode (i : ins) : row := ⟨opcode i,regno i,target i,other i⟩
def read4 (T : memory) (a : ℕ) : row := ⟨T a,T (a+1),T (a+2),T (a+3)⟩
theorem fetch (P : prog) (q : ℕ) : read4 (image P) (q*4) = encode (P q) :=
begin
  rw [nat.mul_comm],
  induction q with n ih generalizing P,
  { refl },
  { exact ih (λ i, P (i+1)) }
end

-- A running state tracks the output selector as an immutable parameter.
structure cfg := (pc x y d : ℕ)
def obs := sum cfg ℕ
def go (q a b d : ℕ) : obs := sum.inl ⟨q,a,b,d⟩
def final (v : ℕ) : obs := sum.inr v
def spec (a b d : ℕ) : ins → obs
| stop := final (if d = 0 then a else b)
| (inc0 j) := go j (a+1) b d
| (inc1 j) := go j a (b+1) d
| (test0 z p) := if a = 0 then go z a b d else go p (a-1) b d
| (test1 z p) := if b = 0 then go z a b d else go p a (b-1) d
def M (P : prog) : obs → obs
| (sum.inl s) := spec s.x s.y s.d (P s.pc)
| (sum.inr v) := final v

-- Semantics of the fragment used by the extracted AST.
-- The pointer is a separate read-only array T. Variables have distinct slots.
def store := ℕ → ℕ
def expr := memory → store → ℕ
def lit (n : ℕ) : expr := λ _ _, n
def var (n : ℕ) : expr := λ _ s, s n
def get (e : expr) : expr := λ T s, T (e T s)
def plus (a b : expr) : expr := λ T s, a T s + b T s
def minus (a b : expr) : expr := λ T s, a T s - b T s
def times (a b : expr) : expr := λ T s, a T s * b T s
def eqn (a b : expr) (T : memory) (s : store) : bool :=
  if a T s = b T s then tt else ff
def put (i : ℕ) (v : ℕ) (s : store) : store := λ j, if j = i then v else s j
-- inl = continue, inr = break (retain the environment)
def cmd := memory → store → sum store store
def assign (i : ℕ) (e : expr) : cmd := λ T s, sum.inl (put i (e T s) s)
def skipc : cmd := λ _ s, sum.inl s
def brk : cmd := λ _ s, sum.inr s
def bindc (b : store → sum store store) : sum store store → sum store store
| (sum.inl s) := b s
| (sum.inr s) := sum.inr s
def seqc (a b : cmd) : cmd := λ T s,
  bindc (b T) (a T s)
def branch (g : memory → store → bool) (a b : cmd) : cmd :=
  λ T s, cond (g T s) (a T s) (b T s)
-- Slot map: 0 pc, 1 x, 2 y, 3 selector, 4 input x, 5 input y,
-- 6 address, 7 opcode, 8 register, 9 zero/next, 10 nonzero.

def emptyMem : memory := λ _, 0

def initCode : cmd := (seqc (assign 0 (lit 0))
    (seqc (assign 1 (var 4))
    (assign 2 (var 5))))
def dispatch : cmd := (branch (eqn (var 7) (lit 1))
    (seqc (branch (eqn (var 8) (lit 0))
    (assign 1 (plus (var 1) (lit 1)))
    (assign 2 (plus (var 2) (lit 1))))
    (assign 0 (var 9)))
    (branch (eqn (var 8) (lit 0))
    (branch (eqn (var 1) (lit 0))
    (assign 0 (var 9))
    (seqc (assign 1 (minus (var 1) (lit 1)))
    (assign 0 (var 10))))
    (branch (eqn (var 2) (lit 0))
    (assign 0 (var 9))
    (seqc (assign 2 (minus (var 2) (lit 1)))
    (assign 0 (var 10))))))
def output (s : store) : ℕ :=
  cond ((eqn (var 3) (lit 0)) emptyMem s)
    ((var 1) emptyMem s) ((var 2) emptyMem s)
def internal := sum store ℕ
def view : internal → obs
| (sum.inl s) := go (s 0) (s 1) (s 2) (s 3)
| (sum.inr v) := final v
def close : sum store store → internal
| (sum.inl s) := sum.inl s
| (sum.inr s) := sum.inr (output s)
def loopRow (s : store) (w : row) : internal :=
  let s1 := put 7 w.op (put 6 (s 0 * 4) s) in
  if w.op = 0 then close (brk emptyMem s1) else
  close (dispatch emptyMem (put 10 w.k (put 9 w.j (put 8 w.r s1))))
def L (T : memory) : internal → internal
| (sum.inl s) := loopRow s (read4 T (s 0 * 4))
| (sum.inr v) := sum.inr v
def initial (a b d : ℕ) : internal :=
  close (initCode emptyMem (put 5 b (put 4 a (put 3 d (λ _, 0)))))
theorem start_ok (a b d : ℕ) : view (initial a b d) = go 0 a b d := rfl

def restore (s : store) (a b d : ℕ) := put 3 d (put 2 b (put 1 a s))
lemma same (i : ℕ) (s : store) : put i (s i) s = s :=
begin
  apply funext, intro j, unfold put, by_cases h : j = i,
  { rw [h,if_pos rfl] },
  { rw [if_neg h] }
end
lemma local_step (s : store) (a b d : ℕ) (i : ins) :
  view (loopRow (restore s a b d) (encode i)) = spec a b d i :=
begin
  cases i with j j z p z p,
  { cases d; refl },
  { refl },
  { refl },
  { cases a; refl },
  { cases b; refl }
end
theorem cases_ok (s : store) (i : ins) :
  view (loopRow s (encode i)) = spec (s 1) (s 2) (s 3) i :=
begin
  have h := local_step s (s 1) (s 2) (s 3) i,
  unfold restore at h,
  rw [same, same, same] at h,
  exact h
end
theorem one (P : prog) (s : internal) :
  view (L (image P) s) = M P (view s) :=
begin
  cases s with t v,
  { change view (loopRow t (read4 (image P) (t 0 * 4))) = _,
    rw [fetch], exact cases_ok t (P (t 0)) },
  { refl }
end

def run {α : Type} (f : α → α) : ℕ → α → α
| 0 s := s
| (n+1) s := f (run n s)

theorem every_step (P : prog) (s : internal) (n : ℕ) :
  view (run (L (image P)) n s) = run (M P) n (view s) :=
begin
  induction n with k ih,
  { refl },
  { rw [run, one, ih, run] }
end
theorem from_zero (P : prog) (a b d n : ℕ) :
  view (run (L (image P)) n (initial a b d)) = run (M P) n (go 0 a b d) :=
by rw [every_step, start_ok]
theorem result_iff (P : prog) (s : internal) (n v : ℕ) :
  run (L (image P)) n s = sum.inr v ↔ run (M P) n (view s) = final v :=
begin
  rw [← every_step P s n],
  cases run (L (image P)) n s; simp [view, go, final],
  split; intro hval; injection hval with e; rw [e]
end
theorem diverges_iff (P : prog) (s : internal) :
  (∀ n v, run (L (image P)) n s ≠ sum.inr v) ↔
  (∀ n v, run (M P) n (view s) ≠ final v) :=
begin
  split,
  { intros h n v hv, exact h n v ((result_iff P s n v).mpr hv) },
  { intros h n v hv, exact h n v ((result_iff P s n v).mp hv) }
end
-- A finite table can have arbitrary data outside the active rows.
def valid (m : ℕ) : obs → Prop
| (sum.inl s) := s.pc < m
| (sum.inr _) := true
def closed (P : prog) (m : ℕ) : Prop :=
  ∀ w, valid m w → valid m (M P w)
def agrees (P : prog) (T : memory) (m : ℕ) : Prop :=
  ∀ q, q < m → read4 T (q*4) = encode (P q)

theorem finite_one (P : prog) (T : memory) (m : ℕ)
  (h : agrees P T m) (s : internal) (ok : valid m (view s)) :
  view (L T s) = M P (view s) :=
begin
  cases s with t v,
  { change view (loopRow t (read4 T (t 0 * 4))) = _,
    rw [h (t 0) ok], exact cases_ok t (P (t 0)) },
  { refl }
end

theorem finite_run (P : prog) (T : memory) (m : ℕ)
  (hc : closed P m) (h : agrees P T m)
  (s : internal) (ok : valid m (view s)) (n : ℕ) :
  view (run (L T) n s) = run (M P) n (view s) ∧
  valid m (run (M P) n (view s)) :=
begin
  induction n with k ih,
  { exact ⟨rfl,ok⟩ },
  { have hv : valid m (view (run (L T) k s)) := by rw [ih.1]; exact ih.2,
    split,
    { rw [run, finite_one P T m h _ hv, ih.1, run] },
    { exact hc _ ih.2 } }
end

theorem finite_result (P : prog) (T : memory) (m : ℕ)
  (hc : closed P m) (h : agrees P T m)
  (s : internal) (ok : valid m (view s)) (n v : ℕ) :
  run (L T) n s = sum.inr v ↔ run (M P) n (view s) = final v :=
begin
  rw [← (finite_run P T m hc h s ok n).1],
  cases run (L T) n s; simp [view, go, final],
  split; intro hval; injection hval with e; rw [e]
end
theorem finite_diverges (P : prog) (T : memory) (m : ℕ)
  (hc : closed P m) (h : agrees P T m)
  (s : internal) (ok : valid m (view s)) :
  (∀ n v, run (L T) n s ≠ sum.inr v) ↔
  (∀ n v, run (M P) n (view s) ≠ final v) :=
begin
  split,
  { intros h1 n v hv, exact h1 n v ((finite_result P T m hc h s ok n v).mpr hv) },
  { intros h1 n v hv, exact h1 n v ((finite_result P T m hc h s ok n v).mp hv) }
end
def enter (q a b d : ℕ) : internal :=
  sum.inl (put 0 q (restore (λ _, 0) a b d))
theorem all_states (P : prog) (m : ℕ) (hc : closed P m) :
  ∃ T : memory, agrees P T m ∧
    ∀ (q a b d : ℕ), q < m → ∀ n : ℕ,
      view (run (L T) n (enter q a b d)) = run (M P) n (go q a b d) :=
begin
  have h : agrees P (image P) m := λ q _, fetch P q,
  refine ⟨image P, h, _⟩,
  intros q a b d hq n,
  exact (finite_run P (image P) m hc h (enter q a b d) hq n).1
end
-- Syntactic validity is enough. No assumption about which branches are reachable.
def legal (m : ℕ) : ins → Prop
| stop := true
| (inc0 j) := j < m
| (inc1 j) := j < m
| (test0 z p) := z < m ∧ p < m
| (test1 z p) := z < m ∧ p < m
def wellformed (P : prog) (m : ℕ) := ∀ q, q < m → legal m (P q)
lemma legal_step (m a b d : ℕ) (i : ins) (h : legal m i) :
    valid m (spec a b d i) :=
begin
  cases i with j j z p z p,
  { exact trivial },
  { exact h },
  { exact h },
  { change z < m ∧ p < m at h,
    cases a,
    { exact h.1 },
    { exact h.2 } },
  { change z < m ∧ p < m at h,
    cases b,
    { exact h.1 },
    { exact h.2 } }
end
theorem closure (P : prog) (m : ℕ) (h : wellformed P m) : closed P m :=
begin
  intros w hw, cases w with s v,
  { exact legal_step m s.x s.y s.d (P s.pc) (h s.pc hw) },
  { exact trivial }
end
theorem simulation (P : prog) (m : ℕ) (h : wellformed P m) :
  ∃ T : memory, agrees P T m ∧
    ∀ (q a b d : ℕ), q < m → ∀ n : ℕ,
      view (run (L T) n (enter q a b d)) = run (M P) n (go q a b d) :=
all_states P m (closure P m h)
#print axioms simulation
#print axioms all_states
#print axioms finite_run
#print axioms finite_result
#print axioms finite_diverges
#print axioms every_step
#print axioms from_zero
#print axioms result_iff
#print axioms diverges_iff
end Lisan

