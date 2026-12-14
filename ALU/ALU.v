`define AND 4'b0000
`define OR 4'b0001
`define ADD 4'b0010
`define SUB 4'b0011
`define MUL 4'b0100
`define PassB 4'b0101
`define LSL 4'b0110
`define LSR 4'b0111

module ALU(
    output reg [63:0] BusW, // ALU's result 
    input [63:0] BusA,
    input [63:0] BusB,
    input [3:0] ALUCtrl,
    output Zero
);

always @(*) begin
    case(ALUCtrl)
        `AND:    BusW = BusA & BusB;
        `OR:     BusW = BusA | BusB;
        `ADD:    BusW = BusA + BusB;
        `SUB:    BusW = BusA - BusB;
        `MUL:    BusW = BusA * BusB;
        `PassB:  BusW = BusB;
        `LSL:    BusW = BusA << BusB[5:0];   // shift left by shamt (0-63) 		6-BITS FOR 2^6 = 64 and each bus is 64 bits 
        `LSR:    BusW = BusA >> BusB[5:0];   // logical shift right, fills with 0s
        default: BusW = 64'b0;
    endcase
end
assign Zero = (BusW == 64'b0); // sets Zero to 1 if BusW is all 0s

endmodule