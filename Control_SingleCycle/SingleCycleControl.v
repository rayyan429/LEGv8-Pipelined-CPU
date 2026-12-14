// Opcodes ('?' = don't care bits, matched by casez)
`define OPCODE_ANDREG 11'b10001010000   // fixed the github opcoode, lists 10001011000 here, which is the ADD opcode (typo), so fixed
`define OPCODE_ORRREG 11'b10101010000
`define OPCODE_ADDREG 11'b10001011000
`define OPCODE_SUBREG 11'b11001011000
`define OPCODE_MUL    11'b10011011000
`define OPCODE_LSL    11'b11010011011
`define OPCODE_LSR    11'b11010011010

`define OPCODE_ADDIMM 11'b1001000100?
`define OPCODE_SUBIMM 11'b1101000100?

`define OPCODE_MOVZ   11'b110100101??

`define OPCODE_B      11'b000101?????
`define OPCODE_CBZ    11'b10110100???
`define OPCODE_CBNZ   11'b10110101???

`define OPCODE_LDUR   11'b11111000010
`define OPCODE_STUR   11'b11111000000

module SC_Control(
    output reg       Reg2Loc,		// register 2 and what range to use based on R-type or reg destination
    output reg       ALUSrc,		// For the 2nd term of the ALU (B) and whethe its from the register or a sign extended immeddiate 
    output reg       MemtoReg,		// take result from ALU to reg or from data memory 
    output reg       RegWrite,		// write to a register 
    output reg       MemRead,		// read memory 
    output reg       MemWrite,		// write the data memory 
    output reg       Branch,		// branch 
    output reg       Uncondbranch,	// uncond branch 
    output reg [3:0] ALUOp,		// the ALU operations 
    output reg [2:0] SignOp,		// which immediate the sign extender uses based on instruction format, WIDEN FOR Q3
    input      [10:0] opcode
);

// Signop: 00 = I-type, 01 = D-type, 10 = CB-type, 11= B-type, XX = R-type


    // One row of control bits per instruction, in the same column order as the truth table.
    // x = don't care. SignOp: 000=I 001=D 010=CB 011=B 100=IW (instruction word) 101=shamt.  ALUOp: 0000=AND 0001=OR 0010=ADD 0011=SUB 0100=MUL 0101=PassB 0110=LSL 0111=LSR
    reg [14:0] ctrl;

    always @(*) begin
        casez (opcode)
            //                      SignOp  Reg2Loc Branch Uncond MemRead ALUOp    MemtoReg MemWrite ALUSrc RegWrite
            `OPCODE_LDUR:   ctrl = {3'b001,  1'bx,   1'b0,  1'b0,  1'b1,   4'b0010, 1'b1,    1'b0,    1'b1,  1'b1};  // load: base + offset
            `OPCODE_STUR:   ctrl = {3'b001,  1'b1,   1'b0,  1'b0,  1'b0,   4'b0010, 1'bx,    1'b1,    1'b1,  1'b0};  // store: Rt is the data
            `OPCODE_ADDREG: ctrl = {3'bxxx,  1'b0,   1'b0,  1'b0,  1'b0,   4'b0010, 1'b0,    1'b0,    1'b0,  1'b1};  // ADD (register) 			//xx bc R type instruction is left unchanged 
            `OPCODE_SUBIMM: ctrl = {3'b000,  1'bx,   1'b0,  1'b0,  1'b0,   4'b0011, 1'b0,    1'b0,    1'b1,  1'b1};  // SUB (immediate)
            `OPCODE_SUBREG: ctrl = {3'bxxx,  1'b0,   1'b0,  1'b0,  1'b0,   4'b0011, 1'b0,    1'b0,    1'b0,  1'b1};  // SUB (register)
            `OPCODE_ADDIMM: ctrl = {3'b000,  1'bx,   1'b0,  1'b0,  1'b0,   4'b0010, 1'b0,    1'b0,    1'b1,  1'b1};  // ADD (immediate)	
							
	    `OPCODE_MOVZ:   ctrl = {3'b100,  1'bx,   1'b0,  1'b0,  1'b0,   4'b0101, 1'b0,    1'b0,    1'b1,  1'b1};  // MOVZ: PassB sends the shifted immediate to Rd		, ALUSRC = 1 for the immediate 	

            `OPCODE_MUL:    ctrl = {3'bxxx,  1'b0,   1'b0,  1'b0,  1'b0,   4'b0100, 1'b0,    1'b0,    1'b0,  1'b1};  // MUL
            `OPCODE_LSL:    ctrl = {3'b101,  1'bx,   1'b0,  1'b0,  1'b0,   4'b0110, 1'b0,    1'b0,    1'b1,  1'b1};  // LSL: BusA << shamt (shamt via sign extender, ALUSrc = 1)
            `OPCODE_LSR:    ctrl = {3'b101,  1'bx,   1'b0,  1'b0,  1'b0,   4'b0111, 1'b0,    1'b0,    1'b1,  1'b1};  // LSR: BusA >> shamt
            `OPCODE_ANDREG: ctrl = {3'bxxx,  1'b0,   1'b0,  1'b0,  1'b0,   4'b0000, 1'b0,    1'b0,    1'b0,  1'b1};  // AND				//xx bc R type instruction is left unchanged 			
            `OPCODE_ORRREG: ctrl = {3'bxxx,  1'b0,   1'b0,  1'b0,  1'b0,   4'b0001, 1'b0,    1'b0,    1'b0,  1'b1};  // ORR
            `OPCODE_CBZ:    ctrl = {3'b010,  1'b1,   1'b1,  1'b0,  1'b0,   4'b0101, 1'bx,    1'b0,    1'b0,  1'b0};  // ALU passes Rt so Zero can test it
            `OPCODE_CBNZ:   ctrl = {3'b010,  1'b1,   1'b1,  1'b0,  1'b0,   4'b0101, 1'bx,    1'b0,    1'b0,  1'b0};  // same as CBZ; NextPC flips the Zero test using opcode bit 3
            `OPCODE_B:      ctrl = {3'b011,  1'bx,   1'b0,  1'b1,  1'b0,   4'bxxxx, 1'bx,    1'b0,    1'bx,  1'b0};  // jump: ALU not used
            default:        ctrl = 15'b0;                                                                           // undefined opcode: all 0
        endcase
    end

    // split the row into the individual control outputs
    always @(*) {SignOp, Reg2Loc, Branch, Uncondbranch, MemRead, ALUOp, MemtoReg, MemWrite, ALUSrc, RegWrite} = ctrl;

endmodule