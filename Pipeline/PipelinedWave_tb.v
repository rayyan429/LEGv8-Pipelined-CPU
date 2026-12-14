`timescale 1ns / 1ps
`default_nettype none
`define HalfClockPeriod 60                // full clock period is 120 ns

// PipelinedWave_tb.v - runs ONE program on the final pipelined CPU (D3) and dumps a
// waveform (.vcd) for GTKWave. Used by Python_Verification/waves.py.
//
//   vvp wave_sim +start=58 +stop=60 +vcd=forwarding.vcd +bhtpc=80   (addresses in hex)
//
// +bhtpc picks which branch history table entry to show as bht_watch (GTKWave can't
// show a memory array like bht[] directly, so it's copied onto a wire).

module PipelinedWave_tb;
reg        CLK;
reg        Reset;
reg [63:0] startPC;
reg [63:0] stopPC;
reg [63:0] bhtPC;                         // PC of the branch whose predictor counter to watch
reg [8*64-1:0] vcdfile;                   // file name from +vcd=

wire [63:0] MemtoRegOut;
wire [63:0] currentPC;

PipelinedProc uut (.CLK(CLK),
                   .reset(Reset),
                   .startpc(startPC),
                   .currentpc(currentPC),
                   .MemtoRegOut(MemtoRegOut)
                   );

// the 2-bit counter for the branch at bhtPC: 00/01 = guess not taken, 10/11 = guess taken
wire [1:0] bht_watch = uut.bht[bhtPC[7:2]];

initial CLK = 0;
always #`HalfClockPeriod CLK = ~CLK;

integer cycles;

initial begin
    if (!$value$plusargs("start=%h", startPC)) startPC = 64'h0;
    if (!$value$plusargs("stop=%h",  stopPC))  stopPC  = 64'h30;
    if (!$value$plusargs("bhtpc=%h", bhtPC))   bhtPC   = 64'h0;
    if (!$value$plusargs("vcd=%s",   vcdfile)) vcdfile = "pipeline.vcd";
    cycles = 0;

    $dumpfile(vcdfile);
    $dumpvars(0, PipelinedWave_tb);

    Reset = 1;                   // reset fills every pipeline register with a bubble
    @(posedge CLK);              // and loads startPC into the PC
    @(negedge CLK);
    Reset = 0;
end

// stop 2 cycles after the stop instruction leaves WB, so the end of the program is visible
always @(posedge CLK) begin
    if (!Reset) begin
        cycles = cycles + 1;
        if (uut.MEMWB_pc == stopPC) begin
            repeat (2) @(posedge CLK);
            $display("Wrote %0s (%0d cycles)", vcdfile, cycles);
            $finish;
        end
        if (cycles > 1000) begin
            $display("TIMEOUT: never reached PC=%h", stopPC);
            $finish;
        end
    end
end

endmodule

`default_nettype wire
