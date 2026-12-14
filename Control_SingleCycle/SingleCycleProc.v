
`timescale 1ns / 1ps


module SingleCycleProc(
   input      reset, //Active High
   input [63:0]      startpc,
   output reg [63:0] currentpc,
   output [63:0]     MemtoRegOut, // this should be
   // attached to the
   // output of the
   // MemtoReg Mux
   input      CLK
   );
   // Next PC connections
   wire [63:0]      nextpc;       // The next PC, to be updated on clock cycle
   // Instruction Memory connections
   wire [31:0]      instruction;  // The current instruction
   // Parts of instruction
   wire [4:0]      rd;            // The destination register
   wire [4:0]      rm;            // Operand 1
   wire [4:0]      rn;            // Operand 2
   wire [10:0]      opcode;
   // Control wires
   wire      Reg2Loc;
   wire      ALUSrc;
   wire      MemtoReg;
   wire      RegWrite;
   wire      MemRead;
   wire      MemWrite;
   wire      Branch;
   wire      Uncondbranch;
   wire [3:0]      ALUop;
   wire [2:0]      SignOp;
   // Register file connections
   wire [63:0]      regoutA;     // Output A
   wire [63:0]      regoutB;     // Output B
   // ALU connections
   wire [63:0]      aluout;
   wire      zero;
   // Sign Extender connections
   wire [63:0]      extimm;
   // Added connections
   wire [63:0]      aluB;        // ALU input B, after the ALUSrc mux
   wire [63:0]      memout;      // Data memory read data
   // PC update logic
   always @(posedge CLK)
     begin
        if (reset)
          currentpc <= #3 startpc; // non-blocking for clk edge assignment 
        else
          currentpc <= #3 nextpc;
     end
   // Parts of instruction
   assign rd = instruction[4:0];					// destination reg
   assign rm = instruction[9:5];					// 1st reg --> A, different  from ARM legV8 MANUAL 
   assign rn = Reg2Loc ? instruction[4:0] : instruction[20:16];		// 2nd reg lives in different spot dependingon the instruction, R type is the [4:0] and STUR, CBZ 
   assign opcode = instruction[31:21];
   InstructionMemory imem(
  .Data(instruction),
  .Address(currentpc)
  );
   SC_Control SingleCycleControl(                // was "control": the module is named SC_Control
   .Reg2Loc(Reg2Loc),
   .ALUSrc(ALUSrc),
   .MemtoReg(MemtoReg),
   .RegWrite(RegWrite),
   .MemRead(MemRead),
   .MemWrite(MemWrite),
   .Branch(Branch),
   .Uncondbranch(Uncondbranch),
   .ALUOp(ALUop),                // was ALUOp: the wire above is ALUop (names are case sensitive)
   .SignOp(SignOp),
   .opcode(opcode)
   );
   /*
    * Connect the remaining datapath elements below.
    * Do not forget any additional multiplexers that may be required.
    */
   // Registers: read rm and rn, write rd (with the MemtoReg mux output) when RegWrite is on
   RegisterFile rf(
   .BusA(regoutA),
   .BusB(regoutB),
   .BusW(MemtoRegOut),
   .RA(rm),
   .RB(rn),
   .RW(rd),
   .RegWr(RegWrite),
   .Clk(CLK)
   );
   // Immediate from the instruction (low 26 bits), type chosen by SignOp
   SignExtender se(
   .SignExOut(extimm),
   .Instruction(instruction[25:0]),
   .SignOp(SignOp)
   );
   // ALUSrc mux: 0 = register value, 1 = sign-extended immediate
   assign aluB = ALUSrc ? extimm : regoutB;// read data 2 or sign extension with an immediate 
   ALU alu(
   .BusW(aluout),
   .BusA(regoutA),
   .BusB(aluB),
   .ALUCtrl(ALUop),
   .Zero(zero)
   );
   // Data memory: address from the ALU, store data is the second register
   DataMemory dmem(
   .ReadData(memout),
   .Address(aluout),
   .WriteData(regoutB),
   .MemoryRead(MemRead),
   .MemoryWrite(MemWrite),
   .Clock(CLK)
   );
   // MemtoReg mux: 0 = ALU result, 1 = data memory output
   assign MemtoRegOut = MemtoReg ? memout : aluout;			// read data from memory OR use ALU output for ADD, SUB, 
   // Next PC: PC + 4, or PC + offset when the branch is taken
   NextPClogic npc(
   .NextPC(nextpc),
   .CurrentPC(currentpc),
   .SignExtImm64(extimm),
   .Branch(Branch),
   .ALUZero(zero),
   .Uncondbranch(Uncondbranch),
   .BranchNotZero(instruction[24])   // CBZ = 10110100, CBNZ = 10110101: only this bit differs
   );
endmodule
