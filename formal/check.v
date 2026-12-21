// Compare against ISA semantics at time 3 for every assignment at times 1..3.
module check(input clk, input [3:0] sel, input [23:0] fields,
             input [31:0] a,b, output bad);
  wire [9:0] reads;
  wire [7:0] op;
  wire [3:0] dst;
  wire [31:0] result,print_data,store_data;
  wire [11:0] addr;
  wire [6:0] effects;
  slice dut(clk,sel,fields,a,b,reads,op,dst,result,print_data,store_data,addr,effects);
  reg [91:0] first,second;
  always @(posedge clk) begin
    first <= {sel,fields,a,b};
    second <= first;
  end
  wire [3:0] k=second[91:88];
  wire [11:0] imm=second[75:64];
  wire [31:0] x=second[63:32],y=second[31:0];
  reg [7:0] expected;
  reg [31:0] value;
  reg [6:0] mask;
  always @* begin
    mask=7'h40;
    value=0;
    case (k)
      0: begin expected=8'h04; value={20'b0,imm}; end
      1: begin expected=8'hb9; value=x << imm[4:0]; end
      2: begin expected=8'hb7; value=x | {20'b0,imm}; end
      3: begin expected=8'h31; mask=8; end
      4: begin expected=8'ha0; mask=4; end
      5: begin expected=8'h01; mask=2; end
      6: begin expected=8'h10; value=x+y; end
      7: begin expected=8'h12; value=x-y; end
      8: begin expected=8'h03; value=x; end
      9: begin expected=8'h11; value=x+{{20{imm[11]}},imm}; end
      default: begin expected=8'h30; mask=7'h50; end
    endcase
  end
  assign bad= reads!={1'b0,fields[19:16],1'b0,fields[15:12]} ||
              op!=expected || effects!=mask ||
              (mask[6] && (dst!=second[87:84] || (!mask[4] && result!=value))) ||
              (mask[4] && addr!=x[11:0]+imm) ||
              (mask[3] && (addr!=y[11:0]+imm || store_data!=x)) ||
              (mask[2] && print_data!=x);
endmodule
