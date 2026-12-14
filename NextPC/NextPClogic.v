module NextPClogic(
    output reg [63:0] NextPC,
    input [63:0] CurrentPC,
    input [63:0] SignExtImm64,
    input Branch,
    input ALUZero,
    input Uncondbranch,
    input BranchNotZero     // 0 = CBZ (branch if zero), 1 = CBNZ (branch if not zero); instruction[24]
);

wire [63:0] CurPCInc;
wire [63:0] BranchPC;
wire sel;

assign CurPCInc = CurrentPC + 64'h4;
assign BranchPC = CurrentPC + SignExtImm64;
assign sel = (Branch & (ALUZero ^ BranchNotZero)) | Uncondbranch;   // XOR flips the zero test for CBNZ

always@(*) begin
    if (sel == 0)
        NextPC = CurPCInc;
    else
        NextPC = BranchPC;
end
endmodule