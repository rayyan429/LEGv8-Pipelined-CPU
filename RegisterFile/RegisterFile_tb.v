`timescale 1ns / 1ps

module RegisterFile_tb;

    // DUT signals
    reg  [63:0] BusW;
    reg  [4:0]  RA, RB, RW;
    reg         RegWr, Clk;
    wire [63:0] BusA, BusB;

    // bookkeeping
    reg  [63:0] shadow [0:31];      // expected contents of each register
    reg  [63:0] rand_val;
    integer     i;
    integer     errors = 0;
    integer     tests  = 0;

    RegisterFile uut (
        .BusA(BusA), .BusB(BusB), .BusW(BusW),
        .RA(RA), .RB(RB), .RW(RW),
        .RegWr(RegWr), .Clk(Clk)
    );

    // clock: 10 ns period
    initial Clk = 0;
    always #5 Clk = ~Clk; // clock flips every 5 ns between posedge and negedge

    // check task — compares a read against the expected value
    task check;
        input [4:0]  addr;
        input [63:0] actual, expected;
        input [255:0] label;
        begin
            tests = tests + 1;
            if (actual !== expected) begin
                errors = errors + 1;
                $display("FAIL %0s: reg %0d read %h, expected %h", label, addr, actual, expected);
            end
            else
                $display("PASS %0s: reg %0d read %h", label, addr, actual);
        end
    endtask

    initial begin
        $dumpfile("RegisterFile.vcd");
        $dumpvars(0, RegisterFile_tb);

        RegWr = 0;  BusW = 0;  RA = 0;  RB = 0;  RW = 0;

        // ---- PASS 1: write enable ON ----
        // write a random value to each register, then read it back
        for (i = 0; i < 32; i = i + 1) begin
            rand_val = {$random, $random};        // $random is 32 bits, so concatenate two

            @(negedge Clk);                       // set up away from the rising edge
            RW    = i[4:0];
            BusW  = rand_val;
            RegWr = 1;
            @(posedge Clk);                       // write lands here
            #1;

            shadow[i] = (i == 31) ? 64'd0 : rand_val;   // reg 31 writes are dropped

            RegWr = 0;
            RA = i[4:0];
            RB = i[4:0];
            #5;                                   // wait out the #3 output delay

            check(i[4:0], BusA, shadow[i], "write-enabled, BusA");
            check(i[4:0], BusB, shadow[i], "write-enabled, BusB");
        end

        // ---- PASS 2: write enable OFF ----
        // attempt a different random value; register should NOT change
        for (i = 0; i < 32; i = i + 1) begin
            rand_val = {$random, $random};

            @(negedge Clk);
            RW    = i[4:0];
            BusW  = rand_val;
            RegWr = 0;                            // disabled — write must be dropped
            @(posedge Clk);
            #1;

            // shadow[i] deliberately NOT updated: the old value should still be there

            RA = i[4:0];
            RB = i[4:0];
            #5;

            check(i[4:0], BusA, shadow[i], "write-disabled, BusA");
            check(i[4:0], BusB, shadow[i], "write-disabled, BusB");
        end

        // ---- XZR specific checks ----
        @(negedge Clk);
        RW = 5'd31;  BusW = 64'hDEAD_BEEF_DEAD_BEEF;  RegWr = 1; // easy to spot value
        @(posedge Clk);
        #1;
        RegWr = 0;
        RA = 5'd31;  RB = 5'd31;
        #5;
        check(5'd31, BusA, 64'd0, "XZR write ignored, BusA");
        check(5'd31, BusB, 64'd0, "XZR write ignored, BusB");

        $display("=== %0d checks run, %0d errors ===", tests, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else             $display("RESULT: FAILED");
        $finish;                               
    end

endmodule