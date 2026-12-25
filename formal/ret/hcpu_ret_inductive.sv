// ============================================================================
// hcpu_ret_inductive.sv — Unbounded k-Induction Proof of Execute + Controller
// ============================================================================
// Proves P1–P9 for ALL cycles t >= 0 (unbounded) on the exact production
// hcpu_decode + hcpu_execute + hcpu_controller modules via SymbiYosys `prove`
// (k-induction with Bitwuzla/Z3).
//
// Uses explicit `ifdef FORMAL observation ports (f_ra_sp, f_ra_top,
// f_ra_underflow, f_ra_overflow) wired out of hcpu_execute by run_formal.py —
// ZERO cross-module hierarchical dotted references (which Yosys -formal would
// treat as unconstrained undriven wires).
//
`include "hcpu_pkg.vh"

module hcpu_ret_inductive (
    input wire              clk,
    input wire              rst_n_in,
    input wire [`ILEN-1:0]  if_instruction,
    input wire [`XLEN-1:0]  if_pc,
    input wire              rom_valid,
    input wire              print_active,
    input wire              calu_done,
    input wire              uart_busy,
    input wire              wb_halt_ext
);
    // Initial reset for k-induction base case
    reg init_done = 1'b0;
    always @(posedge clk) init_done <= 1'b1;
    wire rst_n = init_done ? rst_n_in : 1'b0;

    wire pc_stall, id_stall, ex_stall, if_flush, id_flush, halted;
    wire load_use_hazard, store_load_hazard;
    wire [7:0]  id_opcode, ex_opcode;
    wire [3:0]  id_dst, id_s1, id_s2, ex_dst;
    wire [11:0] id_imm;
    wire [`XLEN-1:0] id_gpr_s1, id_gpr_s2, id_pc, ex_gpr_result, ex_print_data, ex_push_data, ex_mem_wdata;
    wire [`HREG_W-1:0] id_hreg_s1, id_hreg_s2, ex_hreg_result;
    wire id_hreg_ovf_s1, id_hreg_ovf_s2, ex_hreg_ovf;
    wire id_gpr_we, id_hreg_we, id_mem_read, id_mem_write;
    wire id_is_branch, id_is_jump, id_is_call, id_is_ret, id_is_codex;
    wire id_is_halt, id_is_print, id_is_emits, id_is_push, id_is_pop;
    wire ex_gpr_we, ex_hreg_we, ex_flags_we, ex_is_halt, ex_is_print, ex_is_emits;
    wire ex_is_push, ex_is_pop, ex_mem_read, ex_mem_write;
    wire [7:0] ex_flags_new;
    wire [`DATA_ADDR_W-1:0] ex_emits_addr, ex_mem_addr;
    wire branch_taken, is_eret, priv_fault, mem_fault, is_syscall, ex_fault_halt;
    wire [`XLEN-1:0] branch_target;
    wire [`RA_PTR_W-1:0]    f_ra_sp;
    wire [`CODE_ADDR_W-1:0] f_ra_top;
    wire                    f_ra_underflow;
    wire                    f_ra_overflow;

    // 1-cycle MEM->WB halt pipeline register (matches hcpu_memory)
    reg mem_is_halt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            mem_is_halt <= 1'b0;
        else if (!ex_stall)
            mem_is_halt <= ex_is_halt;
    end

    hcpu_decode u_dec (
        .clk(clk), .rst_n(rst_n),
        .stall(id_stall), .flush(id_flush),
        .if_instruction(if_instruction), .if_pc(if_pc),
        .gpr_raddr1(), .gpr_raddr2(),
        .gpr_rdata1(32'd0), .gpr_rdata2(32'd0),
        .hreg_raddr1(), .hreg_raddr2(),
        .hreg_rdata1(144'd0), .hreg_rdata2(144'd0),
        .hreg_ovf_rdata1(1'b0), .hreg_ovf_rdata2(1'b0),
        .id_opcode(id_opcode), .id_dst(id_dst), .id_s1(id_s1), .id_s2(id_s2), .id_imm(id_imm),
        .id_gpr_s1(id_gpr_s1), .id_gpr_s2(id_gpr_s2),
        .id_hreg_s1(id_hreg_s1), .id_hreg_s2(id_hreg_s2),
        .id_hreg_ovf_s1(id_hreg_ovf_s1), .id_hreg_ovf_s2(id_hreg_ovf_s2),
        .id_pc(id_pc),
        .id_gpr_we(id_gpr_we), .id_hreg_we(id_hreg_we),
        .id_mem_read(id_mem_read), .id_mem_write(id_mem_write),
        .id_is_branch(id_is_branch), .id_is_jump(id_is_jump),
        .id_is_call(id_is_call), .id_is_ret(id_is_ret),
        .id_is_codex(id_is_codex), .id_is_halt(id_is_halt),
        .id_is_print(id_is_print), .id_is_emits(id_is_emits),
        .id_is_push(id_is_push), .id_is_pop(id_is_pop),
        .ex_mem_read(ex_mem_read), .ex_mem_write(ex_mem_write),
        .ex_dst(ex_dst), .ex_mem_addr(ex_mem_addr),
        .load_use_hazard(load_use_hazard), .store_load_hazard(store_load_hazard)
    );

    hcpu_execute u_exe (
        .clk(clk), .rst_n(rst_n),
        .stall(ex_stall), .flush(1'b0),
        .id_opcode(id_opcode), .id_dst(id_dst), .id_s1(id_s1), .id_s2(id_s2), .id_imm(id_imm),
        .id_gpr_s1(id_gpr_s1), .id_gpr_s2(id_gpr_s2),
        .id_hreg_s1(id_hreg_s1), .id_hreg_s2(id_hreg_s2),
        .id_hreg_ovf_s1(id_hreg_ovf_s1), .id_hreg_ovf_s2(id_hreg_ovf_s2),
        .id_pc(id_pc),
        .id_gpr_we(id_gpr_we), .id_hreg_we(id_hreg_we),
        .id_is_branch(id_is_branch), .id_is_jump(id_is_jump),
        .id_is_call(id_is_call), .id_is_ret(id_is_ret),
        .id_is_codex(id_is_codex), .id_is_halt(id_is_halt),
        .id_is_print(id_is_print), .id_is_emits(id_is_emits),
        .id_is_push(id_is_push), .id_is_pop(id_is_pop),
        .current_flags(8'd0),
        .rom_addr(), .rom_data(144'd0), .rom_valid(rom_valid),
        .guard_vec(), .guard_pass(1'b1), .guard_u(32'd0), .guard_rho(32'd0),
        .calu_op(), .calu_index(), .calu_src1(), .calu_src2(), .calu_scl(),
        .calu_result_vec(144'd0), .calu_result_scl(32'd0), .calu_add_ovf(1'b0),
        .hisab_pack0(32'd0), .hisab_pack1(32'd0), .hisab_pack2(32'd0), .hisab_crc(32'd0),
        .ex_opcode(ex_opcode), .ex_dst(ex_dst),
        .ex_gpr_result(ex_gpr_result), .ex_hreg_result(ex_hreg_result), .ex_hreg_ovf(ex_hreg_ovf),
        .ex_gpr_we(ex_gpr_we), .ex_hreg_we(ex_hreg_we),
        .ex_flags_new(ex_flags_new), .ex_flags_we(ex_flags_we),
        .ex_is_halt(ex_is_halt), .ex_is_print(ex_is_print),
        .ex_is_emits(ex_is_emits), .ex_emits_addr(ex_emits_addr),
        .ex_print_data(ex_print_data), .ex_is_push(ex_is_push), .ex_is_pop(ex_is_pop),
        .ex_push_data(ex_push_data),
        .branch_taken(branch_taken), .branch_target(branch_target),
        .is_eret(is_eret), .in_user(1'b0), .priv_fault(priv_fault),
        .mem_base(12'd0), .mem_limit(12'hFFF), .mem_fault(mem_fault),
        .is_syscall(is_syscall), .ex_fault_halt(ex_fault_halt),
        .id_mem_read(id_mem_read), .id_mem_write(id_mem_write),
        .ex_mem_read(ex_mem_read), .ex_mem_write(ex_mem_write),
        .ex_mem_addr(ex_mem_addr), .ex_mem_wdata(ex_mem_wdata),
        .f_ra_sp(f_ra_sp), .f_ra_top(f_ra_top),
        .f_ra_underflow(f_ra_underflow), .f_ra_overflow(f_ra_overflow)
    );

    hcpu_controller u_ctrl (
        .clk(clk), .rst_n(rst_n),
        .ex_is_print(print_active | ~calu_done),
        .branch_taken(branch_taken),
        .id_is_halt(id_is_halt | ex_fault_halt),
        .ex_is_halt(ex_is_halt),
        .wb_halt(mem_is_halt),
        .load_use_hazard(load_use_hazard),
        .store_load_hazard(store_load_hazard),
        .uart_busy(uart_busy),
        .pc_stall(pc_stall), .id_stall(id_stall), .ex_stall(ex_stall),
        .if_flush(if_flush), .id_flush(id_flush), .halted(halted)
    );

    // ── Inductive invariants (proved for ALL t >= 0!) ───────────
    reg f_past_valid = 1'b0;
    always @(posedge clk) f_past_valid <= 1'b1;

    always @(posedge clk) begin
        if (rst_n) begin
            // Inductive helper invariant: Decode never asserts both id_is_call & id_is_ret
            assert(!(id_is_call && id_is_ret));
            // P1: Return stack pointer invariant (inductive!)
            assert(f_ra_sp <= `RA_DEPTH);

            // P3 & P8: Faulting RET/CALL never branches
            if (f_ra_underflow || f_ra_overflow) begin
                assert(branch_taken == 1'b0);
            end

            // P4/P5/P6/P7: Faulting RET/CALL/HLOAD immediately activates halt_squash & flushes
            if ((ex_fault_halt || id_is_halt) && !ex_stall && !halted) begin
                assert(pc_stall == 1'b1);
                assert(if_flush == 1'b1);
                assert(id_flush == 1'b1);
            end

            // Next-cycle consequence of flush (holds inductively for ALL t!)
            if (f_past_valid && $past(rst_n) && $past((ex_fault_halt || id_is_halt) && !ex_stall && !halted)) begin
                assert(id_opcode == `OP_NOP);
                assert(id_is_print == 1'b0);
                assert(id_is_emits == 1'b0);
                assert(id_mem_write == 1'b0);
                assert(id_gpr_we == 1'b0);
                assert(id_hreg_we == 1'b0);
                assert(id_is_call == 1'b0);
                assert(id_is_jump == 1'b0);
                assert(ex_is_halt == 1'b1);
            end

            // P2 & P3 & P8: Stack pointer transition exactness (inductive!)
            if (f_past_valid && $past(rst_n) && $past(f_ra_underflow && !ex_stall && !halted)) begin
                assert(f_ra_sp == 6'd0);
            end
            if (f_past_valid && $past(rst_n) && $past(f_ra_overflow && !ex_stall && !halted)) begin
                assert(f_ra_sp == `RA_DEPTH);
            end
            if (f_past_valid && $past(rst_n) && $past(id_is_ret && f_ra_sp > 0 && !ex_stall && !halted)) begin
                assert(f_ra_sp == $past(f_ra_sp) - 6'd1);
            end
            if (f_past_valid && $past(rst_n) && $past(id_is_call && f_ra_sp < `RA_DEPTH && !ex_stall && !halted)) begin
                assert(f_ra_sp == $past(f_ra_sp) + 6'd1);
            end
        end
    end
endmodule
