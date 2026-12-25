// Phase P9 — Unbounded Black-Box Formal Verification of Coupled hcpu_fetch.v + hcpu_trap.v
// ========================================================================================
// Verifies untouched production RTL purely through public module ports (zero hierarchical
// white-box taps, zero RTL modifications) via SymbiYosys + Bitwuzla (`mode prove` & `mode cover`):
//   - hcpu_fetch.v : BRAM clock-enable, reset zeroing, 2-cycle redirect/flush shadow
//                    (pc_valid=0, if_pc=0, NOP), stall freeze, branch target latch (commit e7b5a2d)
//   - hcpu_trap.v  : Reset in MODE_SUPER, 0-NOP TRAP_EPC bypass on ERET (commit 346984d),
//                    0-NOP TRAP_MODE privilege drop on ERET, non-maskable exceptions
//                    (PRIV/MEM/SYSCALL) vs maskable interrupts (TIMER/UART/ILLEGAL),
//                    in_trap re-entry lock, deterministic priority & EPC selection
//                    (pc_fault vs if_pc), MODE_SUPER escalation, RO CSR protection
//   - Coupled      : Both shadow cycles after any fetch redirect/flush strictly hold
//                    pc_valid=0 and suppress trap_redirect (preventing spurious epc=0).
//
// Mandatory Negative Controls (Rule D.16):
//   SABOTAGE = 0 : Sound production proof (must PASS in `mode prove` & `mode cover`)
//   SABOTAGE = 1 : Ignore 0-NOP TRAP_EPC bypass (reproduces commit 346984d -> MUST FAIL)
//   SABOTAGE = 2 : Tie hcpu_trap.pc_valid = 1'b1 (reproduces commit 073b968 -> MUST FAIL)

`include "hcpu_pkg.vh"

module hcpu_trap_fetch_formal #(
    parameter integer SABOTAGE = 0
)(
    input  wire              clk,
    input  wire              rst_n,

    // Symbolic inputs to hcpu_fetch
    input  wire              f_stall,
    input  wire              f_flush,
    input  wire              f_branch_taken,
    input  wire [`XLEN-1:0]  f_branch_target,
    input  wire [`ILEN-1:0]  f_imem_data,

    // Symbolic inputs to hcpu_trap
    input  wire              f_src_timer,
    input  wire              f_src_uart_rx,
    input  wire              f_src_illegal,
    input  wire              f_src_priv,
    input  wire              f_src_mem,
    input  wire              f_src_syscall,
    input  wire [`XLEN-1:0]  f_pc_fault,
    input  wire              f_reg_we,
    input  wire [3:0]        f_reg_sel,
    input  wire [`XLEN-1:0]  f_reg_wdata,
    input  wire              f_eret
);

    // ── 1. Production Fetch Unit ─────────────────────────────────
    wire [`CODE_ADDR_W-1:0] imem_addr;
    wire                    imem_ce;
    wire [`ILEN-1:0]        if_instruction;
    wire [`XLEN-1:0]        if_pc;
    wire                    fetch_pc_valid;

    hcpu_fetch u_fetch (
        .clk           (clk),
        .rst_n         (rst_n),
        .stall         (f_stall),
        .flush         (f_flush),
        .branch_taken  (f_branch_taken),
        .branch_target (f_branch_target),
        .imem_addr     (imem_addr),
        .imem_ce       (imem_ce),
        .imem_data     (f_imem_data),
        .if_instruction(if_instruction),
        .if_pc         (if_pc),
        .pc_valid      (fetch_pc_valid)
    );

    // ── 2. Production Trap Unit (coupled to fetch's if_pc & pc_valid) ──
    wire             trap_pc_valid_in = (SABOTAGE == 2) ? 1'b1 : fetch_pc_valid;
    wire [`XLEN-1:0] reg_rdata;
    wire             trap_redirect;
    wire [`XLEN-1:0] trap_target;
    wire             in_trap;
    wire             in_user;

    hcpu_trap u_trap (
        .clk          (clk),
        .rst_n        (rst_n),
        .src_timer    (f_src_timer),
        .src_uart_rx  (f_src_uart_rx),
        .src_illegal  (f_src_illegal),
        .src_priv     (f_src_priv),
        .src_mem      (f_src_mem),
        .src_syscall  (f_src_syscall),
        .pc_now       (if_pc),
        .pc_valid     (trap_pc_valid_in),
        .pc_fault     (f_pc_fault),
        .reg_we       (f_reg_we),
        .reg_sel      (f_reg_sel),
        .reg_wdata    (f_reg_wdata),
        .reg_rdata    (reg_rdata),
        .eret         (f_eret),
        .trap_redirect(trap_redirect),
        .trap_target  (trap_target),
        .in_trap      (in_trap),
        .in_user      (in_user)
    );

    // ── Past-Valid Tracking (for k-induction) ────────────────────
    reg f_past_valid  = 1'b0;
    reg f_past2_valid = 1'b0;
    always @(posedge clk) begin
        f_past_valid  <= 1'b1;
        f_past2_valid <= f_past_valid;
    end

    wire any_nonmask = f_src_priv || f_src_mem || f_src_syscall;
    wire any_mask    = f_src_timer || f_src_uart_rx || f_src_illegal;
    wire [7:0] raw_pending = {2'b00, f_src_syscall, f_src_mem, f_src_priv,
                              f_src_illegal, f_src_uart_rx, f_src_timer};

    // ── Combinational Black-Box Architectural Contracts ──────────
    always @(*) begin
        // P9.F0: BRAM clock-enable is exact complement of stall
        assert(imem_ce == !f_stall);

        // P9.T0: PENDING read-back matches raw cause inputs on every cycle
        if (f_reg_sel == `REG_TRAP_PENDING)
            assert(reg_rdata == {24'd0, raw_pending});

        // P9.T0b: MODE[0] read-back matches !in_user on every cycle
        if (f_reg_sel == `REG_TRAP_MODE)
            assert(reg_rdata[0] == !in_user);

        // P9.T2: TRAP_EPC 0-NOP ERET Bypass (commit 346984d) + ERET priority
        if (f_eret) begin
            assert(trap_redirect == 1'b1);
            if (f_reg_we && (f_reg_sel == `REG_TRAP_EPC)) begin
                if (SABOTAGE == 1)
                    assert(trap_target == reg_rdata);  // SABOTAGED: ignores 0-NOP bypass
                else
                    assert(trap_target == f_reg_wdata);
            end else if (f_reg_sel == `REG_TRAP_EPC) begin
                assert(trap_target == reg_rdata);
            end
        end else begin
            // P9.T2b: Non-ERET trap target equals VECTOR CSR
            if (f_reg_sel == `REG_TRAP_VECTOR)
                assert(trap_target == reg_rdata);

            // P9.T4a: Non-maskable exceptions ALWAYS fire regardless of enable when !in_trap & pc_valid
            if (any_nonmask && !in_trap && fetch_pc_valid)
                assert(trap_redirect == 1'b1);

            // P9.T4b: Maskable-only sources cannot fire when enable == 0
            if ((f_reg_sel == `REG_TRAP_ENABLE) && (reg_rdata[7:0] == 8'd0) && !any_nonmask)
                assert(trap_redirect == 1'b0);

            // P9.T4c: No sources active -> no trap
            if (!any_nonmask && !any_mask)
                assert(trap_redirect == 1'b0);

            // P9.T5: No re-entry while trap_active (in_trap)
            if (in_trap)
                assert(trap_redirect == 1'b0);

            // P9.T6: Empty front-end (fetch_pc_valid == 0) suppresses trap entry
            if (!fetch_pc_valid)
                assert(trap_redirect == 1'b0);
        end
    end

    // ── Sequential / Unbounded Inductive Contracts ───────────────
    always @(posedge clk) begin
        // P9.F1 & P9.T1: Synchronous observation immediately after reset
        if (f_past_valid && rst_n && !$past(rst_n)) begin
            // Fetch reset state
            assert(imem_addr == {`CODE_ADDR_W{1'b0}});
            assert(if_instruction == {`OP_NOP, 24'h000000});
            assert(if_pc == 32'd0);
            assert(fetch_pc_valid == 1'b0);
            // Trap reset state (lands in supervisor)
            assert(in_user == 1'b0);
            assert(in_trap == 1'b0);
            if (!f_eret)
                assert(trap_redirect == 1'b0);
            if (f_reg_sel == `REG_TRAP_VECTOR)  assert(reg_rdata == 32'd0);
            if (f_reg_sel == `REG_TRAP_EPC)     assert(reg_rdata == 32'd0);
            if (f_reg_sel == `REG_TRAP_CAUSE)   assert(reg_rdata == 32'd0);
            if (f_reg_sel == `REG_TRAP_ENABLE)  assert(reg_rdata == 32'd0);
            if (f_reg_sel == `REG_TRAP_MODE)    assert(reg_rdata == 32'd3); // {prev=SUPER, mode=SUPER}
        end

        // Active clock-edge transitions (no reset on current or previous cycle)
        if (f_past_valid && rst_n && $past(rst_n)) begin
            // ── Fetch stage transitions ──────────────────────────
            if ($past(f_flush) || $past(f_branch_taken)) begin
                // P9.F2a: Cycle +1 after redirect/flush -> bubble & pc_valid=0
                assert(if_instruction == {`OP_NOP, 24'h000000});
                assert(if_pc == 32'd0);
                assert(fetch_pc_valid == 1'b0);
                // P9.F5: Branch target latched into imem_addr
                if ($past(f_branch_taken))
                    assert(imem_addr == $past(f_branch_target[`CODE_ADDR_W-1:0]));
                else
                    assert(imem_addr == $past(imem_addr));
                // P9.T6_COUPLED_1: Cycle +1 after redirect -> trap suppressed unless ERET
                if (!f_eret)
                    assert(trap_redirect == 1'b0);
            end else if ($past(f_stall)) begin
                // P9.F3: Stall holds entire observable fetch state
                assert(imem_addr == $past(imem_addr));
                assert(if_instruction == $past(if_instruction));
                assert(if_pc == $past(if_pc));
                assert(fetch_pc_valid == $past(fetch_pc_valid));
            end else begin
                // P9.F4: Normal non-stalled fetch advances imem_addr by 1 (mod 2^CODE_ADDR_W)
                assert(imem_addr == ($past(imem_addr) + {{(`CODE_ADDR_W-1){1'b0}}, 1'b1}));
            end

            // P9.F2b & P9.T6_COUPLED_2: 2-cycle redirect shadow invariant (commit e7b5a2d)
            // After redirect at t-2, if t-1 did not redirect or stall (warmup cycle),
            // then at cycle t pc_valid is STILL 0, if_pc is 0, and trap cannot fire!
            if (f_past2_valid && $past(rst_n, 2) &&
                ($past(f_flush, 2) || $past(f_branch_taken, 2)) &&
                !$past(f_flush) && !$past(f_branch_taken) && !$past(f_stall)) begin
                assert(fetch_pc_valid == 1'b0);
                assert(if_pc == 32'd0);
                assert(if_instruction == {`OP_NOP, 24'h000000});
                if (!f_eret)
                    assert(trap_redirect == 1'b0);
            end

            // ── Trap unit transitions ────────────────────────────
            if ($past(f_eret)) begin
                // P9.T3: ERET clears in_trap and installs prev_at_eret (0-NOP TRAP_MODE bypass)
                assert(in_trap == 1'b0);
                if ($past(f_reg_we) && ($past(f_reg_sel) == `REG_TRAP_MODE))
                    assert(in_user == ($past(f_reg_wdata[1]) == `MODE_USER));
                else if ($past(f_reg_sel) == `REG_TRAP_MODE)
                    assert(in_user == ($past(reg_rdata[1]) == `MODE_USER));
            end else if ($past(trap_redirect)) begin
                // P9.T7: Trap entry escalates to MODE_SUPER, locks in_trap, saves EPC & priority cause
                assert(in_trap == 1'b1);
                assert(in_user == 1'b0);
                if (!($past(f_reg_we) && ($past(f_reg_sel) == `REG_TRAP_MODE)) &&
                    (f_reg_sel == `REG_TRAP_MODE))
                    assert(reg_rdata[1] == !$past(in_user));
                if (!($past(f_reg_we) && ($past(f_reg_sel) == `REG_TRAP_EPC)) &&
                    (f_reg_sel == `REG_TRAP_EPC)) begin
                    if ($past(any_nonmask) && !$past(any_mask))
                        assert(reg_rdata == $past(f_pc_fault));
                    else if (!$past(any_nonmask))
                        assert(reg_rdata == $past(if_pc));
                end
                // Priority check: lowest-index active exception wins when no maskable IRQ fires
                if (!$past(any_mask) && (f_reg_sel == `REG_TRAP_CAUSE)) begin
                    if ($past(f_src_priv))
                        assert(reg_rdata[2:0] == `TRAP_PRIV);
                    else if ($past(f_src_mem))
                        assert(reg_rdata[2:0] == `TRAP_MEM);
                    else if ($past(f_src_syscall))
                        assert(reg_rdata[2:0] == `TRAP_SYSCALL);
                end
            end else begin
                // P9.T8: Without ERET or trap entry, mode & in_trap cannot mutate even on MMIO writes
                assert(in_user == $past(in_user));
                assert(in_trap == $past(in_trap));
            end

            // P9.T8b: Software writes to writable CSRs take effect on next cycle
            if ($past(f_reg_we)) begin
                if (($past(f_reg_sel) == `REG_TRAP_VECTOR) && (f_reg_sel == `REG_TRAP_VECTOR))
                    assert(reg_rdata == $past(f_reg_wdata));
                if (($past(f_reg_sel) == `REG_TRAP_EPC) && (f_reg_sel == `REG_TRAP_EPC))
                    assert(reg_rdata == $past(f_reg_wdata));
                if (($past(f_reg_sel) == `REG_TRAP_ENABLE) && (f_reg_sel == `REG_TRAP_ENABLE))
                    assert(reg_rdata == {24'd0, $past(f_reg_wdata[7:0])});
                if (($past(f_reg_sel) == `REG_TRAP_MODE) && (f_reg_sel == `REG_TRAP_MODE))
                    assert(reg_rdata[1] == $past(f_reg_wdata[1]));
            end
        end

        // ── Non-Vacuity Cover Properties (verified in `mode cover`) ──
        if (f_past2_valid && rst_n && $past(rst_n)) begin
            // C1: Same-cycle STORE TRAP_EPC + ERET bypasses to distinct target
            cover(f_eret && f_reg_we && (f_reg_sel == `REG_TRAP_EPC) && (f_reg_wdata != reg_rdata) && (trap_target == f_reg_wdata));
            // C2: Same-cycle STORE TRAP_MODE(USER) + ERET drops from MODE_SUPER to MODE_USER
            cover($past(f_eret) && $past(f_reg_we) && ($past(f_reg_sel) == `REG_TRAP_MODE) && ($past(f_reg_wdata[1]) == `MODE_USER) && !$past(in_user) && in_user);
            // C3: Non-maskable privilege fault fires from user mode and escalates to supervisor
            cover($past(trap_redirect) && !$past(f_eret) && $past(f_src_priv) && $past(in_user) && !in_user && in_trap);
            // C4: Valid non-zero PC interrupt fires after fetch warmup
            cover(trap_redirect && !f_eret && f_src_timer && (if_pc != 32'd0) && fetch_pc_valid);
            // C5: Enabled timer interrupt suppressed during redirect 2nd shadow cycle (pc_valid==0)
            cover($past(f_branch_taken, 2) && !$past(f_branch_taken) && !$past(f_flush) && !$past(f_stall) && !f_eret && f_src_timer && !in_trap && !fetch_pc_valid && !trap_redirect);
        end
    end

endmodule
