-- Phase P8: Software Call-Stack Frame Preservation (SP_CALL in 0x400..0x6FF, FP = R14)
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).

namespace LisanFunctions

structure frame_state :=
(fp : ℕ)
(sp_call : ℕ)
(ret_id : ℕ)

def push_frame (st : frame_state) (locals_size new_ret_id : ℕ) : frame_state :=
{ fp := st.sp_call,
  sp_call := st.sp_call + locals_size + 2,
  ret_id := new_ret_id }

def pop_frame (st : frame_state) (saved_fp saved_ret_id : ℕ) : frame_state :=
{ fp := saved_fp,
  sp_call := st.fp,
  ret_id := saved_ret_id }

-- Push followed by pop restores exact caller frame pointer, stack pointer, and return ID
theorem call_return_frame_roundtrip (st : frame_state) (locals_size new_ret_id : ℕ) :
  pop_frame (push_frame st locals_size new_ret_id) st.fp st.ret_id = st :=
begin
  cases st,
  refl
end

-- Stack pointer strictly increases on non-empty frame allocation
theorem push_frame_advances_sp (st : frame_state) (locals_size new_ret_id : ℕ) :
  st.sp_call < (push_frame st locals_size new_ret_id).sp_call :=
begin
  unfold push_frame,
  dsimp,
  exact nat.lt_succ_of_le (nat.le_trans (nat.le_add_right st.sp_call locals_size) (nat.le_succ _))
end

#print axioms call_return_frame_roundtrip
#print axioms push_frame_advances_sp

end LisanFunctions
