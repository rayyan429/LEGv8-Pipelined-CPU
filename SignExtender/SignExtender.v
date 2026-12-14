`define Itype 3'b000
`define Dtype 3'b001
`define CBtype 3'b010
`define Btype 3'b011
`define MOVZtype 3'b100		// new: MOVZ
`define SHAMTtype 3'b101		// new: LSL/LSR shift amount

module SignExtender(
    output reg [63:0] SignExOut,
    input [25:0] Instruction,
    input [2:0] SignOp		// widened from 2 bits to 3 so MOVZ (100) fits
);

  always @(*) begin // output regs can only be assigned inside procedure block
        case (SignOp)
            `Itype:  SignExOut = {52'b0,Instruction[21:10]}; 				// 12-BIT IMMEDIATE 
            `Dtype:  SignExOut = {{55{Instruction[20]}},Instruction[20:12]};		// 9-BIT OFFSET
            `CBtype: SignExOut = {{43{Instruction[23]}},Instruction[23:5],2'b00};	// 19-BIT BRANCH OFFSET + PC HOLDS BYTE OFFSET TO INCREASE EACH TIME X4
            `Btype:  SignExOut = {{36{Instruction[25]}},Instruction[25:0],2'b00};	// 26-BIT BRANCH ADDRESS/OFFSET
            `MOVZtype: SignExOut = {48'b0,Instruction[20:5]} << {Instruction[22:21],4'b0000};	// 16-BIT IMMEDIATE (20:5) SHIFTED LEFT BY hw*16 (HALF WORD) (22:21) = 0/16/32/48, TIMES 16 

		// LAST 2 BITS IN IW OPCODE ARE FOR HW--> TELLS INSTRUCTION WHERE TO PUT IMMEDIATE, 00, 01, 10, 11 

            `SHAMTtype: SignExOut = {58'b0,Instruction[15:10]};				// 6-BIT SHIFT AMOUNT (shamt) FOR LSL/LSR, ZERO-EXTENDED

            default: SignExOut = {38'b0,Instruction[25:0]};				// R-TYPE REMAINS UNCHANGED PASS WITH NO ADJUSTMENTS
        endcase
    end

endmodule