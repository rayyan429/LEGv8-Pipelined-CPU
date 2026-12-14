
# PRINTS WHEN A WRITE NSTRUCTION FINISHES


`timescale 1ns / 1ps
`default_nettype none                 
`define HalfClockPeriod 60                // full clock period is 120 ns

module SingleCycleTrace_tb;
// INPUTS
reg        CLK;
reg        Reset;
reg [63:0] startPC;
reg [63:0] stopPC;                        // new: the PC to stop after

// OUTPUTS
wire [63:0] MemtoRegOut;                 
wire [63:0] currentPC;
`timescale 1ns / 1ps
`default_nettype none
`define HalfClockPeriod 60                // full clock period is 120 ns

// SingleCycleTrace_tb.v - runs ONE program on the CPU and prints a commit log
// in the same format as legv8_iss.py, so verify.py can compare them.
//
//   vvp trace_sim +start=70 +stop=84      (addresses in hex)

module SingleCycleTrace_tb;
// INPUTS
reg        CLK;
reg        Reset;
reg [63:0] startPC;
reg [63:0] stopPC;                        // the PC to stop after

// OUTPUTS
wire [63:0] MemtoRegOut;
wire [63:0] currentPC;

integer cycles;                           // watchdog counter

// INSTANTIATE UUT
SingleCycleProc uut (.CLK(CLK),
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
    if (!$value$plusargs("start=%h", startPC)) startPC = 64'h0;   // default: Program 1
    if (!$value$plusargs("stop=%h",  stopPC))  stopPC  = 64'h30;
    cycles = 0;

    Reset = 1;                   // hold the CPU in reset
    @(posedge CLK);              // CPU loads startPC into its PC on this edge
    @(negedge CLK);              // wait half a cycle (avoids a race with the rising edge)
    Reset = 0;                   // release: from the next rising edge on, instructions run
end

// COMMIT LOG: at each rising edge the signals still belong to the instruction
// that is finishing (the PC and register file update right after the edge).
always @(posedge CLK) begin
    if (!Reset) begin
        // register write (writes to X31/XZR are dropped, so don't print them)
        if (uut.RegWrite === 1'b1 && uut.rd != 5'd31)
            $display("PC=%016h INST=%08h X%0d=%016h",
                     currentPC, uut.instruction, uut.rd, MemtoRegOut);

        // memory write (STUR): address comes from the ALU, data from register B
        if (uut.MemWrite === 1'b1)
            $display("PC=%016h INST=%08h MEM[%016h]=%016h",
                     currentPC, uut.instruction, uut.aluout, uut.regoutB);

        // stop once the stop instruction has committed
        if (currentPC == stopPC) $finish;

        // watchdog: give up if the program never reaches stopPC
        cycles = cycles + 1;
        if (cycles > 500000) begin
            $display("TIMEOUT: never reached PC=%h", stopPC);
            $finish;
        end
    end
end

endmodule

`default_nettype wire                     // restore the default for any files compiled after this one

