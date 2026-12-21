// Verification fixture for the production HCPU decode and execute registers.
// Inputs change independently each cycle. No stall, flush, reset or user mode.
module slice(input clk, input [3:0] sel, input [23:0] fields,
             input [31:0] a,b,
             output [9:0] reads, output [7:0] op, output [3:0] dst,
             output [31:0] result, print_data, store_data,
             output [11:0] addr, output [6:0] effects);
  wire [7:0] code = sel==0 ? 8'h04 : sel==1 ? 8'hb9 :
                    sel==2 ? 8'hb7 : sel==3 ? 8'h31 :
                    sel==4 ? 8'ha0 : sel==5 ? 8'h01 :
                    sel==6 ? 8'h10 : sel==7 ? 8'h12 :
                    sel==8 ? 8'h03 : sel==9 ? 8'h11 : 8'h30;
  wire [7:0] id;
  wire [3:0] d,s1,s2;
  wire [11:0] imm;
  wire [31:0] x,y;
  wire we,he,rd,wr,halt,pr,em,pu,po,co,br,ju,ca,re;
  hcpu_decode dec(.clk(clk),.rst_n(1'b1),.stall(1'b0),.flush(1'b0),
    .if_instruction({code,fields}),.if_pc(32'b0),
    .gpr_rdata1(a),.gpr_rdata2(b),.gpr_raddr1(reads[9:5]),.gpr_raddr2(reads[4:0]),
    .hreg_rdata1(144'b0),.hreg_rdata2(144'b0),.hreg_ovf_rdata1(1'b0),.hreg_ovf_rdata2(1'b0),
    .ex_mem_read(1'b0),.ex_mem_write(1'b0),.ex_dst(4'b0),.ex_mem_addr(12'b0),
    .id_opcode(id),.id_dst(d),.id_s1(s1),.id_s2(s2),.id_imm(imm),
    .id_gpr_s1(x),.id_gpr_s2(y),.id_gpr_we(we),.id_hreg_we(he),
    .id_mem_read(rd),.id_mem_write(wr),.id_is_halt(halt),.id_is_print(pr),
    .id_is_emits(em),.id_is_push(pu),.id_is_pop(po),.id_is_codex(co),
    .id_is_branch(br),.id_is_jump(ju),.id_is_call(ca),.id_is_ret(re));
  hcpu_execute ex(.clk(clk),.rst_n(1'b1),.stall(1'b0),.flush(1'b0),
    .id_opcode(id),.id_dst(d),.id_s1(s1),.id_s2(s2),.id_imm(imm),
    .id_gpr_s1(x),.id_gpr_s2(y),.id_gpr_we(we),.id_hreg_we(he),
    .id_mem_read(rd),.id_mem_write(wr),.id_is_halt(halt),.id_is_print(pr),
    .id_is_emits(em),.id_is_push(pu),.id_is_pop(po),.id_is_codex(co),
    .id_is_branch(br),.id_is_jump(ju),.id_is_call(ca),.id_is_ret(re),
    .in_user(1'b0),.mem_base(12'b0),.mem_limit(12'hfff),
    .id_pc(32'b0),.current_flags(8'b0),.id_hreg_s1(144'b0),.id_hreg_s2(144'b0),
    .id_hreg_ovf_s1(1'b0),.id_hreg_ovf_s2(1'b0),.rom_valid(1'b0),.rom_data(144'b0),
    .guard_pass(1'b0),.guard_u(32'b0),.guard_rho(32'b0),.calu_add_ovf(1'b0),
    .calu_result_vec(144'b0),.calu_result_scl(32'b0),.hisab_pack0(32'b0),
    .hisab_pack1(32'b0),.hisab_pack2(32'b0),.hisab_crc(32'b0),
    .ex_opcode(op),.ex_dst(dst),.ex_gpr_result(result),.ex_print_data(print_data),
    .ex_mem_wdata(store_data),.ex_mem_addr(addr),
    .ex_gpr_we(effects[6]),.ex_hreg_we(effects[5]),.ex_mem_read(effects[4]),
    .ex_mem_write(effects[3]),.ex_is_print(effects[2]),.ex_is_halt(effects[1]),
    .ex_is_emits(effects[0]));
endmodule
