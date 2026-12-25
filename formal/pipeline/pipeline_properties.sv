// Phase P9 — Formal Pipeline Microarchitectural Properties
// Verifies production RTL modules:
//   1. hcpu_forward.v    — EX > MEM > RF forwarding priority (GPR + 144-bit H-Reg + OVF)
//   2. hcpu_controller.v — load-use/store-load hazard stall, branch flush, halt_squash, halted latch
// Includes SABOTAGE parameter for mandatory negative control (Rule D.16).

`include "hcpu_pkg.vh"

module hcpu_pipeline_formal #(
    parameter integer SABOTAGE = 0
)(
    input  wire        clk,
    input  wire        rst_n,
    // Symbolic inputs for hcpu_forward
    input  wire [3:0]   f_s1, f_s2, f_ex_dst, f_mem_dst,
    input  wire [31:0]  f_rf1, f_rf2, f_ex_val, f_mem_val,
    input  wire [143:0] f_hrf1, f_hrf2, f_hex_val, f_hmem_val,
    input  wire         f_hovf1, f_hovf2, f_hex_ovf, f_hmem_ovf,
    input  wire         f_ex_gwe, f_mem_gwe, f_ex_hwe, f_mem_hwe,
    // Symbolic inputs for hcpu_controller
    input  wire         f_ex_is_print, f_branch, f_id_halt, f_ex_halt, f_wb_halt,
    input  wire         f_load_use, f_store_load, f_uart_busy
);
    // ── 1. Production Forwarding Unit ────────────────────────────
    wire [31:0]  fwd_g1, fwd_g2;
    wire [143:0] fwd_h1, fwd_h2;
    wire         fwd_ho1, fwd_ho2;

    hcpu_forward u_fwd (
        .id_s1(f_s1), .id_s2(f_s2),
        .rf_gpr_s1(f_rf1), .rf_gpr_s2(f_rf2),
        .rf_hreg_s1(f_hrf1), .rf_hreg_s2(f_hrf2),
        .rf_hreg_ovf_s1(f_hovf1), .rf_hreg_ovf_s2(f_hovf2),
        .ex_gpr_we(f_ex_gwe), .ex_hreg_we(f_ex_hwe), .ex_dst(f_ex_dst),
        .ex_gpr_result(f_ex_val), .ex_hreg_result(f_hex_val), .ex_hreg_ovf(f_hex_ovf),
        .mem_gpr_we(f_mem_gwe), .mem_hreg_we(f_mem_hwe), .mem_dst(f_mem_dst),
        .mem_gpr_result(f_mem_val), .mem_hreg_result(f_hmem_val), .mem_hreg_ovf(f_hmem_ovf),
        .fwd_gpr_s1(fwd_g1), .fwd_gpr_s2(fwd_g2),
        .fwd_hreg_s1(fwd_h1), .fwd_hreg_s2(fwd_h2),
        .fwd_hreg_ovf_s1(fwd_ho1), .fwd_hreg_ovf_s2(fwd_ho2)
    );

    // ── 2. Production Pipeline Controller ────────────────────────
    wire pc_stall, id_stall, ex_stall, if_flush, id_flush, halted;
    hcpu_controller u_ctrl (
        .clk              (clk),
        .rst_n            (rst_n),
        .ex_is_print      (f_ex_is_print),
        .branch_taken     (f_branch),
        .id_is_halt       (f_id_halt),
        .ex_is_halt       (f_ex_halt),
        .wb_halt          (f_wb_halt),
        .load_use_hazard  (f_load_use),
        .store_load_hazard(f_store_load),
        .uart_busy        (f_uart_busy),
        .pc_stall         (pc_stall),
        .id_stall         (id_stall),
        .ex_stall         (ex_stall),
        .if_flush         (if_flush),
        .id_flush         (id_flush),
        .halted           (halted)
    );

    // ── Formal Assertions & Covers ───────────────────────────────
    always @(*) begin
        // P9.1: EX forwarding strictly beats MEM forwarding (GPR S1 & S2)
        if (f_ex_gwe && (f_ex_dst == f_s1)) begin
            if (SABOTAGE == 1)
                assert(fwd_g1 == f_mem_val);  // SABOTAGED: wrongly expects MEM to beat EX
            else
                assert(fwd_g1 == f_ex_val);
        end else if (f_mem_gwe && (f_mem_dst == f_s1)) begin
            assert(fwd_g1 == f_mem_val);
        end else begin
            assert(fwd_g1 == f_rf1);
        end

        if (f_ex_gwe && (f_ex_dst == f_s2))
            assert(fwd_g2 == f_ex_val);
        else if (f_mem_gwe && (f_mem_dst == f_s2))
            assert(fwd_g2 == f_mem_val);
        else
            assert(fwd_g2 == f_rf2);

        // P9.2: EX forwarding strictly beats MEM forwarding (144-bit H-Reg + OVF)
        if (f_ex_hwe && (f_ex_dst == f_s1)) begin
            assert(fwd_h1 == f_hex_val);
            assert(fwd_ho1 == f_hex_ovf);
        end else if (f_mem_hwe && (f_mem_dst == f_s1)) begin
            assert(fwd_h1 == f_hmem_val);
            assert(fwd_ho1 == f_hmem_ovf);
        end else begin
            assert(fwd_h1 == f_hrf1);
            assert(fwd_ho1 == f_hovf1);
        end

        // P9.3: Halt-squash safety: whenever id_is_halt or ex_is_halt fires (not globally stalled),
        // younger IF & ID stages are flushed and PC is stalled.
        if ((f_id_halt || f_ex_halt) && !f_ex_is_print && !halted) begin
            assert(pc_stall == 1'b1);
            assert(if_flush == 1'b1);
            assert(id_flush == 1'b1);
        end

        // P9.4: Once halted, entire pipeline is frozen (global stall)
        if (halted) begin
            assert(pc_stall == 1'b1);
            assert(id_stall == 1'b1);
            assert(ex_stall == 1'b1);
            assert(if_flush == 1'b0);
            assert(id_flush == 1'b0);
        end

        // P9.5: Data hazards (load-use / store-load) stall PC and flush ID/EX when not print-stalled/halted
        if ((f_load_use || f_store_load) && !f_ex_is_print && !halted) begin
            assert(pc_stall == 1'b1);
            assert(id_flush == 1'b1);
            assert(ex_stall == 1'b0);
        end

        // Non-vacuity cover properties
        cover(f_ex_gwe && f_mem_gwe && (f_ex_dst == f_s1) && (f_mem_dst == f_s1) && (f_ex_val != f_mem_val));
        cover((f_id_halt || f_ex_halt) && !f_ex_is_print && !halted);
        cover(f_load_use && !f_ex_is_print && !halted);
    end

    // Sequential latch property: once wb_halt is asserted with rst_n=1, halted becomes 1 next cycle
    reg past_valid = 1'b0;
    always @(posedge clk) begin
        past_valid <= 1'b1;
        if (past_valid && rst_n && $past(rst_n) && $past(f_wb_halt))
            assert(halted == 1'b1);
    end
endmodule
