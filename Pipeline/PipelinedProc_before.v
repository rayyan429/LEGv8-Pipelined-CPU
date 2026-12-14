// ============================================================
// VERSION: BEFORE (no forwarding)
// ============================================================
// The "before" for the benchmark: your pipeline with the forwarding unit switched off.
//   - No forwarding: an instruction that needs a value still in EX or MEM waits (stalls)
//     in ID until it has been written back. Back-to-back dependencies cost 2 cycles.
//   - Branches decided in MEM, always guess "not taken" (PC+4).
//     A taken branch flushes the 3 wrong instructions behind it -> 3 wasted cycles.
// Only difference from D1: no forwarding. Used to measure what forwarding buys.
// Benchmark CPI (all 3 benchmarks): 2.40
// ============================================================

// Without pipelining a good amount of our hardware remains idle during a clock cycle 
// pipelining allows for multiple instructions to be done in parallel. WE INCREASE THROUGHPUT AT THE COST OF LATENCY 

`timescale 1ns / 1ps

module PipelinedProc(
    input             reset,         
    input      [63:0] startpc,
    output reg [63:0] currentpc,     // the PC of the instruction being fetched (IF)
    output     [63:0] MemtoRegOut,   // the value being written back (WB)
    input             CLK
);

`define NOP 32'h8B1F03FF             // ADD XZR, XZR, XZR: does nothing, DROPS  THE WRITE TO XZR 

wire stall;                          // load-use hazard: driven by the hazard detection unit after ID/EX.
                                     // Declared up here because the PC and IF/ID use it first.
wire MEM_taken;                      // D1: a taken branch is in MEM (driven in the MEM stage)

// ============================================================
// IF STAGE: fetch
// ============================================================
// PC register, InstructionMemory, PC + 4
wire [31:0] IF_instruction;
wire [63:0] IF_pc = currentpc + 64'd4;
InstructionMemory imem(
	.Data(IF_instruction),
	.Address(currentpc)
);

always @(posedge CLK) begin
    if (reset)
        currentpc <= #3 startpc;
    else if (MEM_taken)              // D1: taken branch in MEM -> jump. Checked BEFORE stall, because
        currentpc <= #3 EXMEM_branchtarget; //     anything stalled behind the branch is on the wrong path anyway
    else if (!stall)                 // stall: freeze the PC so we don't fetch past the held instruction
        currentpc <= #3 IF_pc;
end


// ============================================================
// IF/ID PIPELINE REGISTER
// ============================================================
// carries: instruction, its PC
reg [31:0] IFID_instruction;
reg [63:0] IFID_pc; // we know branch target is PC + offset. HOWEVER, it is computed in EX 2 STAGES LATER. THE REAL PC WOULD HAVE MOVED ON TO THE NEXT INSTRUCTION BY THEN SO WE CARRY OUR OWN PC TO COMPUTE THE RIGHT BRANCH ADDRESS
always @(posedge CLK) begin
    if (reset || MEM_taken) begin    // D1: flush, this instruction was fetched on the wrong path
        IFID_instruction <= #3 `NOP;
	IFID_pc <= #3 64'd0;
    end else if (!stall) begin       // stall: freeze IF/ID so the instruction in ID tries again next cycle
        IFID_instruction <= #3 IF_instruction;
	IFID_pc  <= #3 currentpc;
    end
end


// ============================================================
// ID STAGE: decode, read registers, sign-extend
// ============================================================
// SC_Control, RegisterFile (read side), SignExtender

// --- write-back signals (driven in the WB section at the bottom) ---
// Declared here because the register file below needs them, and Verilog
// wants a name declared before it is used.
wire [4:0]  WB_rd;                 // which register the WB instruction writes
wire        WB_RegWrite;           // does the WB instruction write a register?
// (the value it writes is MemtoRegOut, already declared as an output port)

// --- instruction fields, from the instruction sitting in IF/ID ---
wire [10:0] ID_opcode = IFID_instruction[31:21];
wire [4:0]  ID_rd     = IFID_instruction[4:0];       // destination (and Rt for STUR/CBZ/CBNZ)
wire [4:0]  ID_rm     = IFID_instruction[9:5];       // first source  -> BusA
wire [4:0]  ID_rn;                                   // second source -> BusB (Reg2Loc picks)

// --- control unit ---
wire       ID_Reg2Loc, ID_ALUSrc, ID_MemtoReg, ID_RegWrite,
           ID_MemRead, ID_MemWrite, ID_Branch, ID_Uncondbranch;
wire [3:0] ID_ALUOp;
wire [2:0] ID_SignOp;

SC_Control control(
    .Reg2Loc(ID_Reg2Loc),
    .ALUSrc(ID_ALUSrc),
    .MemtoReg(ID_MemtoReg),
    .RegWrite(ID_RegWrite),
    .MemRead(ID_MemRead),
    .MemWrite(ID_MemWrite),
    .Branch(ID_Branch),
    .Uncondbranch(ID_Uncondbranch),
    .ALUOp(ID_ALUOp),
    .SignOp(ID_SignOp),
    .opcode(ID_opcode)
);

// Reg2Loc: R-type reads [20:16]; STUR/CBZ/CBNZ read Rt from [4:0]
assign ID_rn = ID_Reg2Loc ? IFID_instruction[4:0] : IFID_instruction[20:16];

// CBZ = 10110100, CBNZ = 10110101: bit 24 says "branch if NOT zero"
wire ID_BranchNotZero = IFID_instruction[24];

// --- register file: READ side belongs to ID, WRITE side belongs to WB ---
wire [63:0] rf_busA, rf_busB;      // raw register file outputs

RegisterFile rf(
    .BusA(rf_busA),
    .BusB(rf_busB),
    .BusW(MemtoRegOut),            // WB: value being written back
    .RA(ID_rm),                    // ID: reading
    .RB(ID_rn),                    // ID: reading
    .RW(WB_rd),                    // WB: the OLDER instruction's destination, not ID_rd!
    .RegWr(WB_RegWrite),           // WB: the older instruction's RegWrite
    .Clk(CLK)
);

// Write-through bypass: the register file only stores WB's value at the END of
// the cycle, but ID reads during the cycle. If WB is writing the same register ID
// is reading right now, hand ID the new value directly instead of the stale one.
wire [63:0] ID_regoutA = (WB_RegWrite && WB_rd != 5'd31 && WB_rd == ID_rm) ? MemtoRegOut : rf_busA;
wire [63:0] ID_regoutB = (WB_RegWrite && WB_rd != 5'd31 && WB_rd == ID_rn) ? MemtoRegOut : rf_busB;

// --- sign extender ---
wire [63:0] ID_extimm;
SignExtender se(
    .SignExOut(ID_extimm),
    .Instruction(IFID_instruction[25:0]),
    .SignOp(ID_SignOp)
);

// ============================================================
// ID/EX PIPELINE REGISTER
// ============================================================
// carries: regoutA, regoutB, extimm, rd, PC
//          + control: EX (ALUSrc, ALUOp), M (MemRead, MemWrite, Branch, Uncondbranch), WB (RegWrite, MemtoReg)

// data
reg [63:0] IDEX_pc, IDEX_regoutA, IDEX_regoutB, IDEX_extimm;
reg [4:0]  IDEX_rd, IDEX_rm, IDEX_rn;
reg [31:0] IDEX_instruction;        // trace only: lets the testbench see which instruction commits
// EX control (used next stage, then dropped)
reg        IDEX_ALUSrc;
reg [3:0]  IDEX_ALUOp;
// M control (passed on to EX/MEM)
reg        IDEX_MemRead, IDEX_MemWrite, IDEX_Branch, IDEX_Uncondbranch, IDEX_BranchNotZero;
// WB control (passed on all the way to MEM/WB)
reg        IDEX_RegWrite, IDEX_MemtoReg;

always @(posedge CLK) begin
    if (reset || stall || MEM_taken) begin
        // bubble: all control 0, so this slot writes nothing and branches nowhere
        // (on a stall this is the 1-cycle gap that lets the load get ahead)
        // (on MEM_taken the instruction in ID was on the wrong path: flush it)
        IDEX_ALUSrc   <= #3 1'b0;  IDEX_ALUOp <= #3 4'b0;
        IDEX_MemRead  <= #3 1'b0;  IDEX_MemWrite <= #3 1'b0;
        IDEX_Branch   <= #3 1'b0;  IDEX_Uncondbranch <= #3 1'b0;  IDEX_BranchNotZero <= #3 1'b0;
        IDEX_RegWrite <= #3 1'b0;  IDEX_MemtoReg <= #3 1'b0;
        IDEX_pc <= #3 64'd0;  IDEX_regoutA <= #3 64'd0;  IDEX_regoutB <= #3 64'd0;
        IDEX_extimm <= #3 64'd0;  IDEX_rd <= #3 5'd31;
        IDEX_rm <= #3 5'd31;  IDEX_rn <= #3 5'd31;   
        IDEX_instruction <= #3 `NOP;
    end else begin
        // data
        IDEX_pc      <= #3 IFID_pc;
        IDEX_regoutA <= #3 ID_regoutA;
        IDEX_regoutB <= #3 ID_regoutB;
        IDEX_extimm  <= #3 ID_extimm;
        IDEX_rd      <= #3 ID_rd;
        IDEX_rm      <= #3 ID_rm;
        IDEX_rn      <= #3 ID_rn;
        IDEX_instruction <= #3 IFID_instruction;   // trace only
        // EX control
        IDEX_ALUSrc  <= #3 ID_ALUSrc;
        IDEX_ALUOp   <= #3 ID_ALUOp;
        // M control
        IDEX_MemRead       <= #3 ID_MemRead;
        IDEX_MemWrite      <= #3 ID_MemWrite;
        IDEX_Branch        <= #3 ID_Branch;
        IDEX_Uncondbranch  <= #3 ID_Uncondbranch;
        IDEX_BranchNotZero <= #3 ID_BranchNotZero;
        // WB control
        IDEX_RegWrite <= #3 ID_RegWrite;
        IDEX_MemtoReg <= #3 ID_MemtoReg;
    end
end

// ---- HAZARD DETECTION UNIT (load-use) ----
// stall when: the instruction in EX is a LOAD, it writes a real register,
// and the instruction in ID ACTUALLY READS that register on BusA or BusB.
// Forwarding can't fix this case: the loaded value only exists after MEM.
//
// Does the instruction in ID really read each port? (otherwise those bits are an immediate)
//   BusA [9:5]: everything except B (no registers) and CBZ/CBNZ/MOVZ (ALU just passes B)
//   BusB      : STUR (store data), CBZ/CBNZ (tested register), R-type (ALUSrc = 0)
wire ID_readsA = !ID_Uncondbranch && (ID_ALUOp != 4'b0101);
wire ID_readsB = ID_MemWrite || ID_Branch || (!ID_Uncondbranch && !ID_ALUSrc);

// before: without forwarding, ANY producer still in EX or MEM is a hazard, not just loads.
// (A producer in WB is fine: the write-through bypass hands its value to ID.)
wire hazard_EX  = IDEX_RegWrite  && IDEX_rd  != 5'd31 &&
                  ((ID_readsA && IDEX_rd  == ID_rm) || (ID_readsB && IDEX_rd  == ID_rn));
wire hazard_MEM = EXMEM_RegWrite && EXMEM_rd != 5'd31 &&
                  ((ID_readsA && EXMEM_rd == ID_rm) || (ID_readsB && EXMEM_rd == ID_rn));
assign stall = hazard_EX || hazard_MEM;


// ============================================================
// EX STAGE: ALU, branch target
// ============================================================
// ALUSrc mux, ALU, PC + offset
// ---- FORWARDING UNIT ----
// 10 = take from EX/MEM (instruction 1 ahead), 01 = take from MEM/WB (2 ahead), 00 = register file value

// Does the instruction 1 ahead (EX/MEM) write a register AND Is it a real register AND is it the one i'm reading on BusA? 
wire [1:0] ForwardA = 2'b00; // before: forwarding off
wire [1:0] ForwardA_unused = (EXMEM_RegWrite && EXMEM_rd != 5'd31 && EXMEM_rd == IDEX_rm) ? 2'b10 : (WB_RegWrite    && WB_rd    != 5'd31 && WB_rd    == IDEX_rm) ? 2'b01 :2'b00;
wire [1:0] ForwardB = 2'b00; // before: forwarding off
wire [1:0] ForwardB_unused = (EXMEM_RegWrite && EXMEM_rd != 5'd31 && EXMEM_rd == IDEX_rn) ? 2'b10 : (WB_RegWrite    && WB_rd    != 5'd31 && WB_rd    == IDEX_rn) ? 2'b01 :2'b00;

// ---- FORWARDING MUXES ----
wire [63:0] EX_fwdA = (ForwardA == 2'b10) ? EXMEM_aluout : (ForwardA == 2'b01) ? MemtoRegOut :IDEX_regoutA;
wire [63:0] EX_fwdB = (ForwardB == 2'b10) ? EXMEM_aluout : (ForwardB == 2'b01) ? MemtoRegOut :IDEX_regoutB;

wire [63:0] EX_aluB = IDEX_ALUSrc ? IDEX_extimm :EX_fwdB; 
wire [63:0] EX_aluout;
wire        EX_zero;

ALU alu(
    .BusW(EX_aluout),
    .BusA(EX_fwdA),
    .BusB(EX_aluB),
    .ALUCtrl(IDEX_ALUOp),
    .Zero(EX_zero)
);

wire [63:0] EX_branchtarget = IDEX_pc + IDEX_extimm;


// ============================================================
// EX/MEM PIPELINE REGISTER
// ============================================================
// carries: aluout, Zero, regoutB (store data), branch target, rd
//          + control: M, WB
reg [63:0] EXMEM_aluout, EXMEM_regoutB, EXMEM_branchtarget;
reg        EXMEM_zero;
reg [4:0]  EXMEM_rd;
reg [63:0] EXMEM_pc;                // trace only
reg [31:0] EXMEM_instruction;       // trace only
// M control (used next stage, then dropped)
reg        EXMEM_MemRead, EXMEM_MemWrite, EXMEM_Branch, EXMEM_Uncondbranch, EXMEM_BranchNotZero;
// WB control (passed on to MEM/WB)
reg        EXMEM_RegWrite, EXMEM_MemtoReg;

always @(posedge CLK) begin
    if (reset || MEM_taken) begin    // D1: flush, the instruction in EX was on the wrong path
        // bubble: every control signal 0, rd = 31
        EXMEM_MemRead  <= #3 1'b0;  EXMEM_MemWrite <= #3 1'b0;
        EXMEM_Branch   <= #3 1'b0;  EXMEM_Uncondbranch <= #3 1'b0;  EXMEM_BranchNotZero <= #3 1'b0;
        EXMEM_RegWrite <= #3 1'b0;  EXMEM_MemtoReg <= #3 1'b0;
        EXMEM_aluout <= #3 64'd0;  EXMEM_zero <= #3 1'b0;  EXMEM_regoutB <= #3 64'd0;
        EXMEM_branchtarget <= #3 64'd0;  EXMEM_rd <= #3 5'd31;
        EXMEM_pc <= #3 64'd0;  EXMEM_instruction <= #3 `NOP;
    end else begin
        // data
        EXMEM_aluout       <= #3 EX_aluout;
        EXMEM_zero         <= #3 EX_zero;
        EXMEM_regoutB      <= #3 EX_fwdB;     // STUR's store data: Rt's value (not EX_aluB, that's the offset)
        EXMEM_branchtarget <= #3 EX_branchtarget;
        EXMEM_rd           <= #3 IDEX_rd;
        EXMEM_pc           <= #3 IDEX_pc;            // trace only
        EXMEM_instruction  <= #3 IDEX_instruction;   // trace only
        // M control
        EXMEM_MemRead       <= #3 IDEX_MemRead;
        EXMEM_MemWrite      <= #3 IDEX_MemWrite;
        EXMEM_Branch        <= #3 IDEX_Branch;
        EXMEM_Uncondbranch  <= #3 IDEX_Uncondbranch;
        EXMEM_BranchNotZero <= #3 IDEX_BranchNotZero;
        // WB control
        EXMEM_RegWrite <= #3 IDEX_RegWrite;
        EXMEM_MemtoReg <= #3 IDEX_MemtoReg;
    end
end


// ============================================================
// MEM STAGE: data memory
// ============================================================
// DataMemory, branch decision

// D1: decide the branch here. Same formula as NextPClogic.v, using the EX/MEM copies:
// B always jumps; CBZ jumps if Zero, CBNZ if not Zero (BranchNotZero flips the test).
// The CPU always guesses "not taken" (keeps fetching PC+4), so a taken branch
// costs 3 cycles: the 3 younger instructions in IF, ID and EX get flushed.
assign MEM_taken = EXMEM_Uncondbranch | (EXMEM_Branch & (EXMEM_zero ^ EXMEM_BranchNotZero));

wire [63:0] MEM_memout;
DataMemory dmem(
	.ReadData(MEM_memout),
	.Address(EXMEM_aluout),
	.WriteData(EXMEM_regoutB),
	.MemoryRead(EXMEM_MemRead),
	.MemoryWrite(EXMEM_MemWrite),
	.Clock(CLK)
);


// ============================================================
// MEM/WB PIPELINE REGISTER
// ============================================================
// carries: memout, aluout, rd
//          + control: WB
reg [63:0] MEMWB_memout, MEMWB_aluout;
reg [4:0] MEMWB_rd;
reg [63:0] MEMWB_pc;                // trace only
reg [31:0] MEMWB_instruction;       // trace only
reg 	  MEMWB_RegWrite, MEMWB_MemtoReg;

always @(posedge CLK) begin
    if (reset) begin
        // bubble: RegWrite 0, MemtoReg 0, rd 31, data 0
        MEMWB_memout   <= #3 64'd0;
        MEMWB_aluout   <= #3 64'd0;
        MEMWB_rd       <= #3 5'd31;
        MEMWB_RegWrite <= #3 1'b0;
        MEMWB_MemtoReg <= #3 1'b0;
        MEMWB_pc          <= #3 64'd0;
        MEMWB_instruction <= #3 `NOP;
    end else begin
        MEMWB_memout   <= #3 MEM_memout;        // what memory just read
        MEMWB_aluout   <= #3 EXMEM_aluout;      // the ALU result, still riding along
        MEMWB_rd       <= #3 EXMEM_rd;
        MEMWB_RegWrite <= #3 EXMEM_RegWrite;
        MEMWB_MemtoReg <= #3 EXMEM_MemtoReg;
        MEMWB_pc          <= #3 EXMEM_pc;           // trace only
        MEMWB_instruction <= #3 EXMEM_instruction;  // trace only
    end
end


// ============================================================
// WB STAGE: write back
// ============================================================
// MemtoReg mux -> RegisterFile write port
assign MemtoRegOut = MEMWB_MemtoReg ? MEMWB_memout : MEMWB_aluout;
assign WB_rd       = MEMWB_rd;
assign WB_RegWrite = MEMWB_RegWrite;


// ============================================================
// PERFORMANCE COUNTER TAPS (benchmark only, no effect on the CPU)
// ============================================================
// PipelinedBench_tb.v adds these up every cycle.
wire       perf_stall    = stall;                                  // data-hazard stall this cycle
wire       perf_bstall   = 1'b0;                                   // (branches don't stall in this version)
wire       perf_branch   = EXMEM_Branch | EXMEM_Uncondbranch;      // a branch was resolved this cycle
wire       perf_redirect = MEM_taken;                              // ...and the guess (PC+4) was wrong
wire [1:0] perf_flush    = MEM_taken ? 2'd3 : 2'd0;                // wrong-path slots thrown away

endmodule