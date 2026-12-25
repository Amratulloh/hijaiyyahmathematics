// ============================================================================
// Phase P4 — Symbolic Formal Properties Covering All 84 RTL-Implemented H-ISA Opcodes
// Verified via SymbiYosys + Bitwuzla over production hcpu_decode + hcpu_execute + hcpu_mul
// + hcpu_rom + hcpu_guard + hcpu_hisab.
//
// Parameter FAMILY selects which opcode family is checked (to keep SMT queries fast & crisp):
//   0 = System, Arithmetic, & Bitwise/Shift (23 opcodes)
//   1 = Compare, Branch, & Control Flow     (9 opcodes: CMP, CMPI, JMP, JEQ, JNE, JGD, JNGD, CALL, RET)
//   2 = Memory, Stack, I/O, & HALT_ERR      (7 opcodes: LOAD, STORE, PUSH, POP, PRINT, EMITS, HALT_ERR)
//   3 = Codex, Guard, & HISAB               (17 opcodes)
//   4 = All 28 Native Hijaiyyah Letters     (28 opcodes: 0xE0..0xFB)
//
// Parameter SABOTAGE (0 = clean proof, 1 = negative control per family -> MUST FAIL)
// ============================================================================
`include "hcpu_pkg.vh"

module hcpu_opcode_formal #(
    parameter integer FAMILY   = 0,
    parameter integer SABOTAGE = 0
)(
    input  wire        clk,
    input  wire [7:0]  f_op,
    input  wire [3:0]  f_dst,
    input  wire [3:0]  f_s1,
    input  wire [3:0]  f_s2,
    input  wire [11:0] f_imm,
    input  wire [31:0] f_a,
    input  wire [31:0] f_b,
    input  wire [31:0] f_pc,
    input  wire [7:0]  f_flags,
    input  wire [143:0] f_h1,
    input  wire [143:0] f_h2,
    input  wire        f_hovf1,
    input  wire        f_hovf2,
    input  wire [143:0] f_calu_vec,
    input  wire [31:0]  f_calu_scl,
    input  wire         f_calu_ovf
);
    // Reset cleanly on cycle 0, then active on cycles >= 1
    reg [2:0] cyc = 0;
    wire rst_n = (cyc >= 3'd1);
    always @(posedge clk) if (cyc < 3'd7) cyc <= cyc + 3'd1;

    // Constrain f_op to the selected family on active cycles
    wire in_fam0 = (f_op == `OP_NOP || f_op == `OP_HALT || f_op == `OP_MOV || f_op == `OP_MOVI ||
                    f_op == `OP_ERET || f_op == `OP_SYSCALL || f_op == `OP_FRD || f_op == `OP_FWR ||
                    f_op == `OP_ADD || f_op == `OP_ADDI || f_op == `OP_SUB || f_op == `OP_MUL ||
                    f_op == `OP_AND || f_op == `OP_OR || f_op == `OP_XOR || f_op == `OP_NOT ||
                    f_op == `OP_SHL || f_op == `OP_SHR || f_op == `OP_ANDI || f_op == `OP_ORI ||
                    f_op == `OP_XORI || f_op == `OP_SHLI || f_op == `OP_SHRI);
    wire in_fam1 = (f_op == `OP_CMP || f_op == `OP_CMPI || f_op == `OP_JMP || f_op == `OP_JEQ ||
                    f_op == `OP_JNE || f_op == `OP_JGD || f_op == `OP_JNGD ||
                    f_op == `OP_CALL || f_op == `OP_RET);
    wire in_fam2 = (f_op == `OP_LOAD || f_op == `OP_STORE || f_op == `OP_PUSH || f_op == `OP_POP ||
                    f_op == `OP_PRINT || f_op == `OP_EMITS || f_op == `OP_HALT_ERR);
    wire in_fam3 = (f_op == `OP_HLOAD || f_op == `OP_HCADD || f_op == `OP_CGET || f_op == `OP_CSET ||
                    f_op == `OP_CMOV || f_op == `OP_CZERO || f_op == `OP_CEQ || f_op == `OP_CRHO ||
                    f_op == `OP_CU || f_op == `OP_CTHETA || f_op == `OP_CMOD4 ||
                    f_op == `OP_HNRM2 || f_op == `OP_HDIST || f_op == `OP_HDOT ||
                    f_op == `OP_HPACK || f_op == `OP_HCRC || f_op == `OP_HGRD);
    wire in_fam4 = (f_op >= `LETTER_OP_FIRST && f_op <= `LETTER_OP_LAST);

    always @(*) begin
        if (FAMILY == 0) assume(in_fam0);
        if (FAMILY == 1) assume(in_fam1);
        if (FAMILY == 2) assume(in_fam2);
        if (FAMILY == 3) begin
            assume(in_fam3);
            // For HLOAD, valid ROM index 1..28 or 31..36 (invalid index triggers HC-01 halt, tested separately)
            if (f_op == `OP_HLOAD) assume(f_imm >= 12'd1 && f_imm <= 12'd28);
        end
        if (FAMILY == 4) assume(in_fam4);
    end

    wire [31:0] instr = {f_op, f_dst, f_s1, f_s2, f_imm};

    // Instantiate production hcpu_decode + hcpu_execute + hcpu_rom + hcpu_guard + hcpu_hisab
    wire [7:0]   id_opcode;
    wire [3:0]   id_dst, id_s1, id_s2;
    wire [11:0]  id_imm;
    wire [31:0]  id_gpr_s1, id_gpr_s2, id_pc;
    wire [143:0] id_hreg_s1, id_hreg_s2;
    wire         id_hovf1, id_hovf2;
    wire         id_gpr_we, id_hreg_we, id_mem_read, id_mem_write;
    wire         id_is_halt, id_is_print, id_is_emits, id_is_push, id_is_pop;
    wire         id_is_codex, id_is_branch, id_is_jump, id_is_call, id_is_ret;

    hcpu_decode u_dec (
        .clk(clk), .rst_n(rst_n), .stall(1'b0), .flush(1'b0),
        .if_instruction(instr), .if_pc(f_pc),
        .gpr_rdata1(f_a), .gpr_rdata2(f_b), .gpr_raddr1(), .gpr_raddr2(),
        .hreg_rdata1(f_h1), .hreg_rdata2(f_h2),
        .hreg_ovf_rdata1(f_hovf1), .hreg_ovf_rdata2(f_hovf2),
        .hreg_raddr1(), .hreg_raddr2(),
        .ex_mem_read(1'b0), .ex_mem_write(1'b0), .ex_dst(4'd0), .ex_mem_addr(12'd0),
        .load_use_hazard(), .store_load_hazard(),
        .id_opcode(id_opcode), .id_dst(id_dst), .id_s1(id_s1), .id_s2(id_s2), .id_imm(id_imm),
        .id_gpr_s1(id_gpr_s1), .id_gpr_s2(id_gpr_s2), .id_pc(id_pc),
        .id_hreg_s1(id_hreg_s1), .id_hreg_s2(id_hreg_s2),
        .id_hreg_ovf_s1(id_hovf1), .id_hreg_ovf_s2(id_hovf2),
        .id_gpr_we(id_gpr_we), .id_hreg_we(id_hreg_we),
        .id_mem_read(id_mem_read), .id_mem_write(id_mem_write),
        .id_is_halt(id_is_halt), .id_is_print(id_is_print), .id_is_emits(id_is_emits),
        .id_is_push(id_is_push), .id_is_pop(id_is_pop), .id_is_codex(id_is_codex),
        .id_is_branch(id_is_branch), .id_is_jump(id_is_jump),
        .id_is_call(id_is_call), .id_is_ret(id_is_ret)
    );

    wire [`ROM_ADDR_W-1:0] rom_addr;
    wire [143:0] rom_data;
    wire         rom_valid;
    hcpu_rom u_rom (.addr(rom_addr), .data_out(rom_data), .valid(rom_valid));

    wire [143:0] guard_vec;
    wire         guard_pass;
    wire [31:0]  guard_u, guard_rho;
    hcpu_guard u_guard (
        .clk(clk), .rst_n(rst_n),
        .vec(guard_vec),
        .guard_pass(guard_pass),
        .g1_pass(), .g2_pass(), .g3_pass(), .g4_pass(), .t1_pass(), .t2_pass(),
        .u_value(guard_u), .rho_value(guard_rho)
    );

    wire [31:0] hisab_p0, hisab_p1, hisab_p2, hisab_crc;
    hcpu_hisab u_hisab (
        .op         (id_opcode == `OP_HCRC ? 2'd1 : 2'd0),
        .vec_in     (id_hreg_s1),
        .gpr_s1     (id_gpr_s1),
        .gpr_s2     (id_gpr_s2),
        .extra_byte (id_imm[7:0]),
        .pack_word0 (hisab_p0), .pack_word1 (hisab_p1), .pack_word2 (hisab_p2),
        .guard_status(),
        .crc_out    (hisab_crc),
        .done       ()
    );

    wire [2:0]   calu_op;
    wire [11:0]  calu_index;
    wire [143:0] calu_src1, calu_src2;
    wire [31:0]  calu_scl;
    wire [7:0]   ex_opcode, ex_flags_new;
    wire [3:0]   ex_dst;
    wire [31:0]  ex_gpr_result, ex_print_data, ex_push_data, ex_mem_wdata, branch_target;
    wire [143:0] ex_hreg_result;
    wire         ex_hreg_ovf, ex_gpr_we, ex_hreg_we, ex_flags_we;
    wire         ex_is_halt, ex_is_print, ex_is_emits, ex_is_push, ex_is_pop;
    wire         ex_mem_read, ex_mem_write, branch_taken, is_eret, priv_fault, mem_fault, is_syscall, ex_fault_halt;
    wire [11:0]  ex_emits_addr, ex_mem_addr;

    hcpu_execute #(.USE_DSP(1)) u_ex (
        .clk(clk), .rst_n(rst_n), .stall(1'b0), .flush(1'b0),
        .id_opcode(id_opcode), .id_dst(id_dst), .id_s1(id_s1), .id_s2(id_s2), .id_imm(id_imm),
        .id_gpr_s1(id_gpr_s1), .id_gpr_s2(id_gpr_s2),
        .id_hreg_s1(id_hreg_s1), .id_hreg_s2(id_hreg_s2),
        .id_hreg_ovf_s1(id_hovf1), .id_hreg_ovf_s2(id_hovf2),
        .id_pc(id_pc), .id_gpr_we(id_gpr_we), .id_hreg_we(id_hreg_we),
        .id_is_branch(id_is_branch), .id_is_jump(id_is_jump),
        .id_is_call(id_is_call), .id_is_ret(id_is_ret),
        .id_is_codex(id_is_codex), .id_is_halt(id_is_halt),
        .id_is_print(id_is_print), .id_is_emits(id_is_emits),
        .id_is_push(id_is_push), .id_is_pop(id_is_pop),
        .current_flags(f_flags),
        .rom_addr(rom_addr), .rom_data(rom_data), .rom_valid(rom_valid),
        .guard_vec(guard_vec), .guard_pass(guard_pass), .guard_u(guard_u), .guard_rho(guard_rho),
        .calu_op(calu_op), .calu_index(calu_index),
        .calu_src1(calu_src1), .calu_src2(calu_src2), .calu_scl(calu_scl),
        .calu_result_vec(f_calu_vec), .calu_result_scl(f_calu_scl), .calu_add_ovf(f_calu_ovf),
        .hisab_pack0(hisab_p0), .hisab_pack1(hisab_p1), .hisab_pack2(hisab_p2), .hisab_crc(hisab_crc),
        .ex_opcode(ex_opcode), .ex_dst(ex_dst),
        .ex_gpr_result(ex_gpr_result), .ex_hreg_result(ex_hreg_result), .ex_hreg_ovf(ex_hreg_ovf),
        .ex_gpr_we(ex_gpr_we), .ex_hreg_we(ex_hreg_we),
        .ex_flags_new(ex_flags_new), .ex_flags_we(ex_flags_we),
        .ex_is_halt(ex_is_halt), .ex_is_print(ex_is_print), .ex_is_emits(ex_is_emits),
        .ex_emits_addr(ex_emits_addr), .ex_print_data(ex_print_data),
        .ex_is_push(ex_is_push), .ex_is_pop(ex_is_pop), .ex_push_data(ex_push_data),
        .branch_taken(branch_taken), .branch_target(branch_target),
        .is_eret(is_eret), .in_user(1'b0), .priv_fault(priv_fault),
        .mem_base(12'd0), .mem_limit(12'hFFF), .mem_fault(mem_fault),
        .is_syscall(is_syscall), .ex_fault_halt(ex_fault_halt),
        .id_mem_read(id_mem_read), .id_mem_write(id_mem_write),
        .ex_mem_read(ex_mem_read), .ex_mem_write(ex_mem_write),
        .ex_mem_addr(ex_mem_addr), .ex_mem_wdata(ex_mem_wdata)
    );

    // Shadow reference capturing inputs at Decode entry (1 cycle behind ID, 2 cycles behind EX)
    reg [7:0]   d1_op, d2_op, d2_flags;
    reg [3:0]   d1_dst, d2_dst, d1_s1, d2_s1, d1_s2, d2_s2;
    reg [11:0]  d1_imm, d2_imm;
    reg [31:0]  d1_a, d2_a, d1_b, d2_b, d1_pc, d2_pc;
    reg [143:0] d1_h1, d2_h1, d1_h2, d2_h2, d2_calu_vec, d2_rom_data;
    reg [31:0]  d2_calu_scl, d2_guard_u, d2_guard_rho, d2_hp0, d2_hp1, d2_hp2, d2_hcrc;
    reg         d1_hovf1, d2_hovf1, d1_hovf2, d2_hovf2, d2_calu_ovf, d2_guard_pass;

    always @(posedge clk) begin
        d1_op <= f_op; d1_dst <= f_dst; d1_s1 <= f_s1; d1_s2 <= f_s2; d1_imm <= f_imm;
        d1_a <= f_a; d1_b <= f_b; d1_pc <= f_pc;
        d1_h1 <= f_h1; d1_h2 <= f_h2; d1_hovf1 <= f_hovf1; d1_hovf2 <= f_hovf2;

        d2_op <= d1_op; d2_dst <= d1_dst; d2_s1 <= d1_s1; d2_s2 <= d1_s2; d2_imm <= d1_imm;
        d2_a <= d1_a; d2_b <= d1_b; d2_pc <= d1_pc; d2_flags <= f_flags;
        d2_h1 <= d1_h1; d2_h2 <= d1_h2; d2_hovf1 <= d1_hovf1; d2_hovf2 <= d1_hovf2;
        d2_calu_vec <= f_calu_vec; d2_calu_scl <= f_calu_scl; d2_calu_ovf <= f_calu_ovf;
        d2_rom_data <= rom_data; d2_guard_pass <= guard_pass;
        d2_guard_u <= guard_u; d2_guard_rho <= guard_rho;
        d2_hp0 <= hisab_p0; d2_hp1 <= hisab_p1; d2_hp2 <= hisab_p2; d2_hcrc <= hisab_crc;
    end

    wire [31:0] imm_z = {20'd0, d2_imm};
    wire [31:0] imm_s = {{20{d2_imm[11]}}, d2_imm};
    wire [31:0] cmp_diff_r = d2_a - d2_b;
    wire [31:0] cmp_diff_i = d2_a - imm_s;

    always @(posedge clk) begin
        if (cyc >= 3'd3) begin
            // ── FAMILY 0: System, Arithmetic, Bitwise/Shift (23 opcodes) ──
            if (FAMILY == 0) begin
                assert(ex_opcode == d2_op);
                case (d2_op)
                    `OP_NOP:     begin assert(!ex_gpr_we && !ex_hreg_we && !ex_is_halt); end
                    `OP_HALT:    begin assert(ex_is_halt && !ex_gpr_we && !ex_hreg_we); end
                    `OP_MOV:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_a); end
                    `OP_MOVI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == imm_z); end
                    `OP_FRD:     begin assert(ex_gpr_we && ex_dst == d2_dst); end
                    `OP_FWR:     begin assert(ex_flags_we && ex_flags_new == d2_a[7:0] && !ex_gpr_we); end
                    `OP_ERET:    begin assert(!ex_gpr_we && !ex_hreg_we && !ex_is_halt); end
                    `OP_SYSCALL: begin assert(!ex_gpr_we && !ex_hreg_we && !ex_is_halt); end
                    `OP_ADD:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a + d2_b)); end
                    `OP_ADDI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a + imm_s)); end
                    `OP_SUB:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a - d2_b)); end
                    `OP_MUL:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a * d2_b)); end
                    `OP_AND:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a & d2_b)); end
                    `OP_OR:      begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a | d2_b)); end
                    `OP_XOR:     begin
                        if (SABOTAGE == 1)
                            assert(ex_gpr_result == (d2_a | d2_b)); // Intentional wrong spec!
                        else
                            assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a ^ d2_b));
                    end
                    `OP_NOT:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (~d2_a)); end
                    `OP_SHL:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a << d2_b[4:0])); end
                    `OP_SHR:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a >> d2_b[4:0])); end
                    `OP_ANDI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a & imm_z)); end
                    `OP_ORI:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a | imm_z)); end
                    `OP_XORI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a ^ imm_z)); end
                    `OP_SHLI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a << d2_imm[4:0])); end
                    `OP_SHRI:    begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == (d2_a >> d2_imm[4:0])); end
                endcase
            end

            // ── FAMILY 1: Compare, Branch, Control Flow (9 opcodes) ──
            if (FAMILY == 1) begin
                assert(ex_opcode == d2_op);
                case (d2_op)
                    `OP_CMP: begin
                        assert(ex_flags_we && !ex_gpr_we);
                        if (SABOTAGE == 1)
                            assert(ex_flags_new[`FLAG_Z] == (cmp_diff_r != 32'd0)); // Wrong polarity!
                        else
                            assert(ex_flags_new[`FLAG_Z] == (cmp_diff_r == 32'd0));
                        assert(ex_flags_new[`FLAG_LT] == cmp_diff_r[31]);
                    end
                    `OP_CMPI: begin
                        assert(ex_flags_we && !ex_gpr_we);
                        assert(ex_flags_new[`FLAG_Z] == (cmp_diff_i == 32'd0));
                        assert(ex_flags_new[`FLAG_LT] == cmp_diff_i[31]);
                    end
                    `OP_JMP, `OP_JEQ, `OP_JNE, `OP_JGD, `OP_JNGD: begin
                        assert(!ex_gpr_we && !ex_hreg_we && !ex_is_halt);
                    end
                    `OP_CALL: begin assert(!ex_gpr_we && !ex_hreg_we); end
                    `OP_RET:  begin assert(!ex_gpr_we && !ex_hreg_we); end
                endcase
            end

            // ── FAMILY 2: Memory, Stack, I/O, HALT_ERR (7 opcodes) ──
            if (FAMILY == 2) begin
                assert(ex_opcode == d2_op);
                case (d2_op)
                    `OP_LOAD:     begin assert(ex_mem_read && ex_gpr_we && ex_dst == d2_dst && ex_mem_addr == (d2_a[11:0] + d2_imm)); end
                    `OP_STORE:    begin assert(ex_mem_write && !ex_gpr_we && ex_mem_addr == (d2_b[11:0] + d2_imm) && ex_mem_wdata == d2_a); end
                    `OP_PUSH:     begin assert(ex_is_push && !ex_gpr_we && ex_push_data == d2_a); end
                    `OP_POP:      begin assert(ex_is_pop && ex_gpr_we && ex_dst == d2_dst); end
                    `OP_PRINT:    begin assert(ex_is_print && !ex_gpr_we && ex_print_data == d2_a); end
                    `OP_EMITS:    begin
                        if (SABOTAGE == 1)
                            assert(!ex_is_emits); // Wrong spec!
                        else
                            assert(ex_is_emits && !ex_gpr_we && ex_emits_addr == d2_imm);
                    end
                    `OP_HALT_ERR: begin assert(ex_is_halt && !ex_gpr_we && !ex_hreg_we); end
                endcase
            end

            // ── FAMILY 3: Codex, Guard, HISAB (17 opcodes) ──
            if (FAMILY == 3) begin
                assert(ex_opcode == d2_op);
                case (d2_op)
                    `OP_HLOAD:  begin assert(ex_hreg_we && ex_dst == d2_dst && ex_hreg_result == d2_rom_data && !ex_hreg_ovf); end
                    `OP_HCADD:  begin assert(ex_hreg_we && ex_dst == d2_dst && ex_hreg_result == d2_calu_vec && ex_hreg_ovf == (d2_hovf1 | d2_hovf2 | d2_calu_ovf)); end
                    `OP_CGET:   begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_calu_scl); end
                    `OP_CSET:   begin assert(ex_hreg_we && ex_dst == d2_dst && ex_hreg_result == d2_calu_vec && ex_hreg_ovf == d2_hovf2); end
                    `OP_CMOV:   begin assert(ex_hreg_we && ex_dst == d2_dst && ex_hreg_result == d2_h1 && ex_hreg_ovf == d2_hovf1); end
                    `OP_CZERO:  begin
                        if (SABOTAGE == 1)
                            assert(ex_hreg_result == 144'd1); // Wrong identity!
                        else
                            assert(ex_hreg_we && ex_dst == d2_dst && ex_hreg_result == 144'd0 && !ex_hreg_ovf);
                    end
                    `OP_CEQ:    begin assert(ex_flags_we && !ex_gpr_we && ex_flags_new[`FLAG_Z] == (d2_h1 == d2_h2)); end
                    `OP_CRHO:   begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_guard_rho); end
                    `OP_CU:     begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_guard_u); end
                    `OP_CTHETA: begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == {24'd0, d2_h1[7:0]}); end
                    `OP_CMOD4:  begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_calu_scl); end
                    `OP_HNRM2:  begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_calu_scl); end
                    `OP_HDIST:  begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_calu_scl); end
                    `OP_HDOT:   begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_calu_scl); end
                    `OP_HPACK:  begin
                        assert(ex_gpr_we && ex_dst == d2_dst);
                        assert(ex_gpr_result == ((d2_s2 == 4'd0) ? d2_hp0 :
                                                 (d2_s2 == 4'd1) ? d2_hp1 :
                                                 (d2_s2 == 4'd2) ? d2_hp2 : 32'd0));
                    end
                    `OP_HCRC:   begin assert(ex_gpr_we && ex_dst == d2_dst && ex_gpr_result == d2_hcrc); end
                    `OP_HGRD:   begin assert(ex_flags_we && !ex_gpr_we && ex_flags_new[`FLAG_G] == (d2_guard_pass && !d2_hovf1)); end
                endcase
            end

            // ── FAMILY 4: All 28 Native Hijaiyyah Letters (0xE0..0xFB) ──
            if (FAMILY == 4) begin
                assert(ex_opcode == d2_op);
                assert(ex_hreg_we && ex_dst == 4'd0);
                assert(ex_hreg_result == d2_calu_vec);
                assert(ex_hreg_ovf == (d2_hovf1 | d2_calu_ovf));
            end
        end

        // Combinational ROM-index & calu_src2 check for Family 4 at ID stage (cyc >= 2)
        if (FAMILY == 4 && cyc >= 3'd2) begin
            if (SABOTAGE == 1)
                assert(rom_addr == (id_opcode - `LETTER_OP_FIRST)); // Off-by-one!
            else
                assert(rom_addr == ((id_opcode - `LETTER_OP_FIRST) + 6'd1));
            assert(rom_valid == 1'b1);
            assert(calu_op == 3'd0);
            assert(calu_src2 == rom_data);
        end
    end
endmodule
