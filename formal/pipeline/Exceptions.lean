-- Phase P9: Precise Exception & Trap EPC Bypass Obligations
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Mirrors rtl/hcpu_trap.v & rtl/hcpu_top.v (commits e7b5a2d, 346984d, ex_fault_halt).

namespace HcpuExceptions

structure trap_regs :=
(epc        : ℕ)
(mode       : bool)   -- tt = supervisor, ff = user
(cause      : ℕ)
(irq_enable : bool)

-- Hardware EPC bypass: STORE to TRAP_EPC immediately preceding ERET forwards new_epc
def eret_target (tr : trap_regs) (store_epc_in_mem : bool) (store_val : ℕ) : ℕ :=
if store_epc_in_mem then store_val else tr.epc

theorem eret_bypass_zero_distance (tr : trap_regs) (v : ℕ) :
  eret_target tr tt v = v :=
rfl

theorem eret_no_bypass_uses_reg (tr : trap_regs) (v : ℕ) :
  eret_target tr ff v = tr.epc :=
rfl

-- Maskable interrupt gated by pc_valid: never saves pc=0 during redirect shadow
def irq_accepted (irq_req irq_en pc_valid : bool) : bool :=
band irq_req (band irq_en pc_valid)

theorem irq_blocked_in_redirect_shadow (irq_req irq_en : bool) :
  irq_accepted irq_req irq_en ff = ff :=
begin
  unfold irq_accepted,
  cases irq_req; cases irq_en; refl
end

#print axioms eret_bypass_zero_distance
#print axioms eret_no_bypass_uses_reg
#print axioms irq_blocked_in_redirect_shadow

end HcpuExceptions
