`timescale 1ns / 1ps
`default_nettype none
`define HalfClockPeriod 60                // full clock period is 120 ns

// PipelinedTrace_tb.v - runs ONE program on the PIPELINED CPU and prints a commit
// log in the same format as legv8_iss.py, so verify.py can compare them.
// At the end it also prints the performance counters for bench.py:
//   RESULT cycles=... stalls=... bstalls=... branches=... redirects=... flushed=...
//
//   vvp trace_sim +start=88 +stop=b8      (addresses in hex)
//
// Differences from SingleCycleTrace_tb.v:
//   - instructions finish in WB, so register writes are logged from the MEM/WB register
//   - STUR writes memory in MEM, so stores are logged from the EX/MEM register
//   - the PC and instruction come from the trace fields carried down the pipeline

module PipelinedTrace_tb;
// INPUTS
reg        CLK;
reg        Reset;
reg [63:0] startPC;
reg [63:0] stopPC;                        // the PC to stop after

// OUTPUTS
wire [63:0] MemtoRegOut;
wire [63:0] currentPC;

// performance counters (they read the perf_* wires at the bottom of PipelinedProc; they only watch)
integer cycles;       // clock cycles from reset until the stop instruction finishes (also the watchdog)
integer stalls;       // cycles where ID was held for a data hazard
integer bstalls;      // ...of those, a CBZ/CBNZ waiting for its register (D3)
integer branches;     // branches resolved (B, CBZ, CBNZ)
integer redirects;    // branches where the fetch guess was wrong
integer flushed;      // wrong-path instructions thrown away

// INSTANTIATE UUT
PipelinedProc uut (.CLK(CLK),
                   .reset(Reset),
                   .startpc(startPC),
                   .currentpc(currentPC),
                   .MemtoRegOut(MemtoRegOut)
                   );

// CLOCK: starts at 0, flips every 60 ns -> 120 ns period
initial CLK = 0;
always #`HalfClockPeriod CLK = ~CLK;

// START: read start/stop from the command line, then reset into startPC
initial begin
    if (!$value$plusargs("start=%h", startPC)) startPC = 64'h0;
    if (!$value$plusargs("stop=%h",  stopPC))  stopPC  = 64'h30;
    cycles = 0; stalls = 0; bstalls = 0; branches = 0; redirects = 0; flushed = 0;

    Reset = 1;                   // reset fills every pipeline register with a bubble
    @(posedge CLK);              // and loads startPC into the PC
    @(negedge CLK);
    Reset = 0;
end

// COMMIT LOG: at each rising edge the pipeline registers still hold the values
// from the cycle that is ending, so they describe what is committing right now.
always @(posedge CLK) begin
    if (!Reset) begin
        // 0. count this cycle
        cycles    = cycles    + 1;
        stalls    = stalls    + (uut.perf_stall    === 1'b1);
        bstalls   = bstalls   + (uut.perf_bstall   === 1'b1);
        branches  = branches  + (uut.perf_branch   === 1'b1);
        redirects = redirects + (uut.perf_redirect === 1'b1);
        if (^uut.perf_flush !== 1'bx)      // skip unknowns: after the last instruction, IF fetches
            flushed = flushed + uut.perf_flush;  // empty memory (xxxxxxxx) and the guess becomes x

        // 1. register write: the OLDEST instruction (in WB) finishes first
        if (uut.WB_RegWrite === 1'b1 && uut.WB_rd != 5'd31)
            $display("PC=%016h INST=%08h X%0d=%016h",
                     uut.MEMWB_pc, uut.MEMWB_instruction, uut.WB_rd, MemtoRegOut);

        // 2. stop once the stop instruction has left WB. Checked BEFORE the store
        //    below, so a younger STUR already in MEM is not logged.
        if (uut.MEMWB_pc == stopPC) begin
            $display("RESULT cycles=%0d stalls=%0d bstalls=%0d branches=%0d redirects=%0d flushed=%0d",
                     cycles, stalls, bstalls, branches, redirects, flushed);
            $finish;
        end

        // 3. memory write (STUR): happens in MEM, one instruction younger than WB
        if (uut.EXMEM_MemWrite === 1'b1)
            $display("PC=%016h INST=%08h MEM[%016h]=%016h",
                     uut.EXMEM_pc, uut.EXMEM_instruction, uut.EXMEM_aluout, uut.EXMEM_regoutB);

        // watchdog: give up if the program never reaches stopPC
        if (cycles > 500000) begin
            $display("TIMEOUT: never reached PC=%h", stopPC);
            $finish;
        end
    end
end

endmodule

`default_nettype wire                     // restore the default for files compiled after this one