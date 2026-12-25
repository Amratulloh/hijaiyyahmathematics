-- ============================================================================
-- RetSemantics.lean — Machine-Checked Formal Proof of HCPU CALL/RET/HALT
-- Verified with Lean 3.51.1 (core library only; ZERO sorry, ZERO admit,
-- ZERO extra axioms).
-- ============================================================================

namespace HcpuRet

def RA_DEPTH : ℕ := 32

inductive Fault : Type
| none : Fault
| hc01 : Fault  -- HLOAD invalid ROM index
| hc04 : Fault  -- CALL return stack overflow
| hc05 : Fault  -- RET return stack underflow

open Fault

inductive Instr : Type
| nop   : Instr
| halt  : Instr
| movi  : ℕ → ℕ → Instr           -- dst, imm
| store : ℕ → ℕ → Instr           -- src, addr
| print : ℕ → Instr               -- src
| call  : ℕ → Instr               -- target
| ret   : Instr
| hset  : ℕ → ℕ → Instr           -- codex hreg dst, val

open Instr

def Prog := ℕ → Instr

structure ArchState : Type :=
(pc     : ℕ)
(gpr    : ℕ → ℕ)
(hreg   : ℕ → ℕ)
(ram    : ℕ → ℕ)
(rs     : list ℕ)
(flags  : ℕ)
(uart   : list ℕ)
(halted : bool)
(fault  : Fault)

def sp (s : ArchState) : ℕ := s.rs.length

def write_fn (f : ℕ → ℕ) (idx val : ℕ) : ℕ → ℕ :=
  λ k, if k = idx then val else f k

def exec_ret (s : ArchState) : list ℕ → ArchState
| []               := { s with halted := tt, fault := Fault.hc05 }
| (ret_pc :: rest) := { s with pc := ret_pc, rs := rest }

def exec_instr (s : ArchState) : Instr → ArchState
| nop         := { s with pc := s.pc + 1 }
| halt        := { s with halted := tt, fault := Fault.none }
| (movi d v)  := { s with pc := s.pc + 1, gpr := write_fn s.gpr d v }
| (store r a) := { s with pc := s.pc + 1, ram := write_fn s.ram a (s.gpr r) }
| (print r)   := { s with pc := s.pc + 1, uart := s.uart ++ [s.gpr r] }
| (hset d v)  := { s with pc := s.pc + 1, hreg := write_fn s.hreg d v }
| (call tgt)  :=
    if s.rs.length < RA_DEPTH then
      { s with pc := tgt, rs := (s.pc + 1) :: s.rs }
    else
      { s with halted := tt, fault := Fault.hc04 }
| ret         := exec_ret s s.rs

def step (P : Prog) (s : ArchState) : ArchState :=
  if s.halted = tt then s else exec_instr s (P s.pc)

def run_n (P : Prog) : ℕ → ArchState → ArchState
| 0     s := s
| (n+1) s := run_n n (step P s)

-- ============================================================================
-- P1: Return stack safety (0 <= SP <= RA_DEPTH invariant across all n steps)
-- ============================================================================

theorem P1_step_ra_stack_bounds (P : Prog) (s : ArchState)
    (h : sp s ≤ RA_DEPTH) : sp (step P s) ≤ RA_DEPTH :=
begin
  unfold sp step,
  cases h_halt : s.halted,
  { simp only [if_false],
    cases h_ins : P s.pc with d v r a r tgt d v,
    all_goals { simp only [exec_instr] },
    { exact h },
    { exact h },
    { exact h },
    { exact h },
    { exact h },
    -- call case
    { by_cases hlt : s.rs.length < RA_DEPTH,
      { simp only [if_pos hlt, list.length_cons], exact nat.succ_le_of_lt hlt },
      { simp only [if_neg hlt], exact h } },
    -- ret case
    { cases h_rs : s.rs with hd tl,
      { simp only [exec_ret], exact h },
      { simp only [exec_ret],
        have hlen : (hd :: tl).length ≤ RA_DEPTH := by rw ← h_rs; exact h,
        exact le_trans (nat.le_succ tl.length) hlen } },
    { exact h } },
  { simp, exact h }
end

theorem P1_run_ra_stack_bounds (P : Prog) (n : ℕ) (s : ArchState)
    (h : sp s ≤ RA_DEPTH) : sp (run_n P n s) ≤ RA_DEPTH :=
begin
  induction n with k ih generalizing s,
  { exact h },
  { exact ih (step P s) (P1_step_ra_stack_bounds P s h) }
end

-- ============================================================================
-- P2: Valid RET correctness (pops top address, decrements SP by exactly 1)
-- ============================================================================

theorem P2_valid_ret_correctness (P : Prog) (s : ArchState)
    (ret_pc : ℕ) (rest : list ℕ)
    (h_run : s.halted = ff)
    (h_ins : P s.pc = ret)
    (h_rs  : s.rs = ret_pc :: rest) :
    (step P s).pc = ret_pc ∧
    sp (step P s) = sp s - 1 ∧
    (step P s).halted = ff ∧
    (step P s).fault = s.fault :=
begin
  unfold step sp,
  rw [h_run, h_ins],
  simp only [if_false, exec_instr, h_rs, exec_ret, list.length_cons, nat.succ_sub_one],
  exact ⟨rfl, rfl, h_run, rfl⟩
end

-- ============================================================================
-- P3: RET underflow safety (HC-05, halted=tt, SP=0, no wraparound, PC stays)
-- ============================================================================

theorem P3_ret_underflow_safety (P : Prog) (s : ArchState)
    (h_run : s.halted = ff)
    (h_ins : P s.pc = ret)
    (h_emp : s.rs = []) :
    (step P s).halted = tt ∧
    (step P s).fault = Fault.hc05 ∧
    sp (step P s) = 0 ∧
    (step P s).pc = s.pc ∧
    (step P s).rs = [] :=
begin
  simp [step, sp, h_run, h_ins, exec_instr, h_emp, exec_ret]
end

-- ============================================================================
-- P4: Fault suppression — once halted, NO subsequent steps alter ANY state
-- ============================================================================

theorem halted_is_absorbing_step (P : Prog) (s : ArchState)
    (h_halt : s.halted = tt) : step P s = s :=
begin
  simp [step, h_halt]
end

theorem P4_fault_suppression (P : Prog) (k : ℕ) (s : ArchState)
    (h_halt : s.halted = tt) : run_n P k s = s :=
begin
  induction k with m ih,
  { refl },
  { simp only [run_n, halted_is_absorbing_step P s h_halt, ih] }
end

theorem P4_ret_underflow_suppresses_all_younger (P : Prog) (k : ℕ) (s : ArchState)
    (h_run : s.halted = ff)
    (h_ins : P s.pc = ret)
    (h_emp : s.rs = []) :
    run_n P (k + 1) s = { s with halted := tt, fault := Fault.hc05 } :=
begin
  have h1 : step P s = { s with halted := tt, fault := Fault.hc05 } := by
    { simp [step, h_run, h_ins, exec_instr, h_emp, exec_ret] },
  simp only [run_n, h1],
  exact P4_fault_suppression P k { s with halted := tt, fault := Fault.hc05 } rfl
end

-- ============================================================================
-- P5, P6, P7: UART, Register (GPR & Codex H-Reg), and Memory Safety after RET
-- ============================================================================

theorem P5_uart_safety (P : Prog) (k : ℕ) (s : ArchState)
    (h_run : s.halted = ff) (h_ins : P s.pc = ret) (h_emp : s.rs = []) :
    (run_n P (k + 1) s).uart = s.uart :=
begin
  rw P4_ret_underflow_suppresses_all_younger P k s h_run h_ins h_emp
end

theorem P6_register_safety (P : Prog) (k : ℕ) (s : ArchState)
    (h_run : s.halted = ff) (h_ins : P s.pc = ret) (h_emp : s.rs = []) :
    (run_n P (k + 1) s).gpr = s.gpr ∧ (run_n P (k + 1) s).hreg = s.hreg :=
begin
  rw P4_ret_underflow_suppresses_all_younger P k s h_run h_ins h_emp,
  exact ⟨rfl, rfl⟩
end

theorem P7_memory_safety (P : Prog) (k : ℕ) (s : ArchState)
    (h_run : s.halted = ff) (h_ins : P s.pc = ret) (h_emp : s.rs = []) :
    (run_n P (k + 1) s).ram = s.ram :=
begin
  rw P4_ret_underflow_suppresses_all_younger P k s h_run h_ins h_emp
end

-- ============================================================================
-- P8: CALL overflow safety (HC-04, SP=RA_DEPTH preserved, RS & state intact)
-- ============================================================================

theorem P8_call_overflow_safety (P : Prog) (k : ℕ) (s : ArchState) (tgt : ℕ)
    (h_run  : s.halted = ff)
    (h_ins  : P s.pc = call tgt)
    (h_full : sp s = RA_DEPTH) :
    (run_n P (k + 1) s) = { s with halted := tt, fault := Fault.hc04 } ∧
    sp (run_n P (k + 1) s) = RA_DEPTH :=
begin
  have hnotlt : ¬ (s.rs.length < RA_DEPTH) := by
    { unfold sp at h_full, rw h_full, exact lt_irrefl RA_DEPTH },
  have h1 : step P s = { s with halted := tt, fault := Fault.hc04 } := by
    { simp [step, h_run, h_ins, exec_instr, hnotlt] },
  have hr : run_n P (k + 1) s = { s with halted := tt, fault := Fault.hc04 } := by
    { simp only [run_n, h1],
      exact P4_fault_suppression P k { s with halted := tt, fault := Fault.hc04 } rfl },
  split,
  { exact hr },
  { rw hr, exact h_full }
end

-- ============================================================================
-- P9: HALT regression safety
-- ============================================================================

theorem P9_halt_regression_safety (P : Prog) (k : ℕ) (s : ArchState)
    (h_run : s.halted = ff) (h_ins : P s.pc = halt) :
    run_n P (k + 1) s = { s with halted := tt, fault := Fault.none } :=
begin
  have h1 : step P s = { s with halted := tt, fault := Fault.none } := by
    { simp [step, h_run, h_ins, exec_instr] },
  simp only [run_n, h1],
  exact P4_fault_suppression P k { s with halted := tt, fault := Fault.none } rfl
end

-- ============================================================================
-- P10: 5-Stage Pipeline Fault-Squash & Progress Model (matching fixed RTL)
-- ============================================================================

structure PipeState : Type :=
(if_younger : bool)
(id_is_halt : bool)
(id_fault   : bool)
(id_younger : bool)
(ex_is_halt : bool)
(ex_younger : bool)
(wb_halt    : bool)
(halted     : bool)

def pipe_halt_squash (p : PipeState) : bool :=
  (p.id_is_halt || p.id_fault || p.ex_is_halt) && bnot p.halted

def pipe_tick (p : PipeState) : PipeState :=
  if p.halted = tt then p
  else
    let sq := pipe_halt_squash p in
    { if_younger := if sq = tt then ff else p.if_younger,
      id_is_halt := ff,
      id_fault   := ff,
      id_younger := if sq = tt then ff else p.if_younger,
      ex_is_halt := p.id_is_halt || p.id_fault,
      ex_younger := p.id_younger,
      wb_halt    := p.ex_is_halt,
      halted     := p.wb_halt }

theorem P10_ret_fault_halts_in_3_cycles_and_squashes_younger
    (if_y : bool) :
    let p0 : PipeState := ⟨if_y, ff, tt, ff, ff, ff, ff, ff⟩ in
    let p1 := pipe_tick p0 in
    let p2 := pipe_tick p1 in
    let p3 := pipe_tick p2 in
    p1.id_younger = ff ∧
    p1.ex_younger = ff ∧
    p2.ex_younger = ff ∧
    p3.ex_younger = ff ∧
    p3.halted = tt :=
begin
  cases if_y; simp [pipe_tick, pipe_halt_squash]
end

-- Print axioms for every single theorem (must be empty / standard core only!)
#print axioms P1_run_ra_stack_bounds
#print axioms P2_valid_ret_correctness
#print axioms P3_ret_underflow_safety
#print axioms P4_ret_underflow_suppresses_all_younger
#print axioms P5_uart_safety
#print axioms P6_register_safety
#print axioms P7_memory_safety
#print axioms P8_call_overflow_safety
#print axioms P9_halt_regression_safety
#print axioms P10_ret_fault_halts_in_3_cycles_and_squashes_younger

end HcpuRet
