-- Phase P8: Formal Syntax of the 28-Letter Hijaiyyah Language (LISAN)
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Mirrors src/hijaiyyah/lisan/ast_nodes.py (primary repository).
-- Author & Designer: Maulana Amratulloh | HMCL | Amratulloh International Academy Foundation

namespace LisanCompiler

inductive ltype
| t_void | t_int | t_bool | t_str | t_hybit | t_ptr | t_struct : ℕ → ltype

inductive uop
| neg | bit_not | log_not

inductive bop
| add | sub | mul | div | mod
| bit_and | bit_or | bit_xor | shl | shr
| eq | ne | lt | le | gt | ge
| log_and | log_or

-- Canonical 28 Hijaiyyah letters indexed 1..28 (Alif=1 .. Ya=28)
structure letter_idx :=
(idx : ℕ)
(lo : 1 ≤ idx)
(hi : idx ≤ 28)

inductive lexpr
| int_lit : ℕ → lexpr
| bool_lit : bool → lexpr
| var_ref : ℕ → lexpr
| hybit_letter : letter_idx → lexpr
| unary : uop → lexpr → lexpr
| binary : bop → lexpr → lexpr → lexpr
| load_mem : lexpr → lexpr

inductive lstmt
| assign : ℕ → lexpr → lstmt
| print_int : lexpr → lstmt
| seq : lstmt → lstmt → lstmt
| if_stmt : lexpr → lstmt → lstmt → lstmt
| while_stmt : lexpr → lstmt → lstmt
| store_mem : lexpr → lexpr → lstmt
| halt_stmt : lexpr → lstmt
| skip : lstmt

-- Pure arithmetic + variable fragment directly lowered to H-ISA eval stack
def is_arith_op : bop → bool
| bop.add := tt
| bop.sub := tt
| bop.mul := tt
| _       := ff

def is_pure_arith : lexpr → bool
| (lexpr.int_lit _) := tt
| (lexpr.var_ref _) := tt
| (lexpr.binary o l r) := band (is_arith_op o) (band (is_pure_arith l) (is_pure_arith r))
| _ := ff

theorem letter_range_valid (l : letter_idx) : 1 ≤ l.idx ∧ l.idx ≤ 28 :=
⟨l.lo, l.hi⟩

#print axioms letter_range_valid

end LisanCompiler
