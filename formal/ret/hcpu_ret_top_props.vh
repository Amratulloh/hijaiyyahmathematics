// ============================================================================
// hcpu_ret_top_props.vh — Formal SVA Properties P1–P10 inside hcpu_top
// ============================================================================
// Included inside hcpu_top under `ifdef FORMAL by formal/ret/run_formal.py.
// Tested identically on BOTH fixed production RTL (expect PASS) AND pre-fix
// buggy RTL (negative control, expect FAIL).
//
`ifdef FORMAL
    reg f_init_done = 1'b0;
    always @(posedge clk) f_init_done <= 1'b1;

    // Require clean initial reset for cycle 0, then active operation
    always @(*) begin
        if (!f_init_done)
            assume(!rst_n);
        else
            assume(rst_n);
    end

    reg        f_past_valid   = 1'b0;
    reg [5:0]  f_prev_ra_sp   = 6'd0;
    reg        f_prev_ret_uf  = 1'b0;
    reg        f_prev_call_of = 1'b0;
    reg        f_prev_vret    = 1'b0;
    reg        f_prev_vcall   = 1'b0;
    reg        f_prev_halt    = 1'b0;
    reg        f_prev_fault   = 1'b0;
    reg        f_fault_seen   = 1'b0;
    reg [1:0]  f_fault_age    = 2'd0;

    wire f_ret_uf_now   = f_ra_underflow && !ex_stall && !halted;
    wire f_call_of_now  = f_ra_overflow  && !ex_stall && !halted;
    wire f_vret_now     = id_is_ret  && (f_ra_sp > 6'd0) && !ex_stall && !halted;
    wire f_vcall_now    = id_is_call && (f_ra_sp < `RA_DEPTH) && !ex_stall && !halted;
    wire f_halt_now     = id_is_halt && !trap_priv_fault_w && !ex_stall && !halted;
    wire f_ra_fault_now = (f_ra_underflow || f_ra_overflow) && !ex_stall && !halted;

    always @(posedge clk) begin
        if (!rst_n) begin
            f_past_valid   <= 1'b0;
            f_prev_ra_sp   <= 6'd0;
            f_prev_ret_uf  <= 1'b0;
            f_prev_call_of <= 1'b0;
            f_prev_vret    <= 1'b0;
            f_prev_vcall   <= 1'b0;
            f_prev_halt    <= 1'b0;
            f_prev_fault   <= 1'b0;
            f_fault_seen   <= 1'b0;
            f_fault_age    <= 2'd0;
        end else begin
            f_past_valid   <= 1'b1;
            f_prev_ra_sp   <= f_ra_sp;
            f_prev_ret_uf  <= f_ret_uf_now;
            f_prev_call_of <= f_call_of_now;
            f_prev_vret    <= f_vret_now;
            f_prev_vcall   <= f_vcall_now;
            f_prev_halt    <= f_halt_now;
            f_prev_fault   <= f_ra_fault_now;
            if (f_ra_fault_now && !f_fault_seen) begin
                f_fault_seen <= 1'b1;
                f_fault_age  <= 2'd1;
            end else if (f_fault_seen && !ex_stall && f_fault_age < 2'd3) begin
                f_fault_age  <= f_fault_age + 2'd1;
            end
        end
    end

    always @(posedge clk) begin
        if (rst_n) begin
            // P1: Return stack pointer bounds 0 <= SP <= RA_DEPTH
            assert(f_ra_sp <= `RA_DEPTH);

            // P2: Valid RET resolves branch_taken to ra_top and decrements SP by 1
            if (f_vret_now) begin
                assert(branch_taken_w == 1'b1);
                assert(branch_target_w == {{(`XLEN-`CODE_ADDR_W){1'b0}}, f_ra_top});
            end
            if (f_past_valid && f_prev_vret) begin
                assert(f_ra_sp == f_prev_ra_sp - 6'd1);
            end
            if (f_past_valid && f_prev_vcall) begin
                assert(f_ra_sp == f_prev_ra_sp + 6'd1);
            end

            // P3: RET underflow does not branch, keeps SP == 0 (no wraparound)
            if (f_ret_uf_now) begin
                assert(branch_taken_w == 1'b0);
                assert(f_ra_sp == 6'd0);
            end
            if (f_past_valid && f_prev_ret_uf) begin
                assert(f_ra_sp == 6'd0);
                assert(ex_is_halt == 1'b1);
            end

            // P8: CALL overflow does not branch, keeps SP == RA_DEPTH
            if (f_call_of_now) begin
                assert(branch_taken_w == 1'b0);
                assert(f_ra_sp == `RA_DEPTH);
            end
            if (f_past_valid && f_prev_call_of) begin
                assert(f_ra_sp == `RA_DEPTH);
                assert(ex_is_halt == 1'b1);
            end

            // P4/P5/P6/P7: Fault suppression — immediately after RET underflow
            // or CALL overflow, ID/EX MUST be a squashed NOP bubble!
            // Zero younger PRINT, EMITS, STORE, GPR/H-Reg writes, CALL, or JMP!
            if (f_past_valid && f_prev_fault) begin
                assert(id_opcode == `OP_NOP);
                assert(id_is_print == 1'b0);
                assert(id_is_emits == 1'b0);
                assert(id_mem_write == 1'b0);
                assert(id_gpr_we == 1'b0);
                assert(id_hreg_we == 1'b0);
                assert(id_is_call == 1'b0);
                assert(id_is_jump == 1'b0);
            end

            // P9: HALT regression safety
            if (f_past_valid && f_prev_halt) begin
                assert(id_opcode == `OP_NOP);
                assert(id_is_print == 1'b0);
                assert(id_mem_write == 1'b0);
                assert(id_gpr_we == 1'b0);
                assert(id_hreg_we == 1'b0);
            end

            // P10: Progress — 3 non-stalled cycles after fault, halted == 1
            if (f_fault_seen && f_fault_age == 2'd3) begin
                assert(halted == 1'b1);
            end

            // Cover properties: confirm reachability!
            cover(f_ret_uf_now);
            cover(f_vcall_now);
            cover(f_vret_now);
            cover(f_halt_now);
            cover(f_fault_seen && f_fault_age == 2'd3 && halted);
        end
    end
`endif
