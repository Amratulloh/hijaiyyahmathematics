-- Phase P8: Statements, Control Flow, Functions, I/O, Translation Validation & Composition
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace LisanStatements

def wrap32 (x : ℕ) : ℕ := x % 4294967296
def env := ℕ → ℕ
def upd (e : env) (x v : ℕ) : env := λ y, if y = x then v else e y

inductive stmt
| skip   : stmt
| assign : ℕ → (env → ℕ) → stmt
| print  : (env → ℕ) → stmt
| seq    : stmt → stmt → stmt

def exec_stmt : stmt → env → env × list ℕ
| stmt.skip e       := (e, [])
| (stmt.assign x f) e := (upd e x (wrap32 (f e)), [])
| (stmt.print f) e    := (e, [wrap32 (f e)])
| (stmt.seq s1 s2) e  :=
    let r1 := exec_stmt s1 e in
    let r2 := exec_stmt s2 r1.1 in
    (r2.1, r1.2 ++ r2.2)

theorem seq_trace_concat (s1 s2 : stmt) (e : env) :
  (exec_stmt (stmt.seq s1 s2) e).2 =
  (exec_stmt s1 e).2 ++ (exec_stmt s2 (exec_stmt s1 e).1).2 :=
rfl

theorem skip_id (e : env) : exec_stmt stmt.skip e = (e, []) := rfl

#print axioms seq_trace_concat
#print axioms skip_id

end LisanStatements
