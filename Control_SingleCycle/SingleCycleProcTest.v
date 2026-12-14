`timescale 1ns / 1ps

`define STRLEN 32
`define HalfClockPeriod 60
`define ClockPeriod `HalfClockPeriod * 2 // FUL CLK PERIOD IS  120 NS

module SingleCycleProcTest_v;

   initial
     begin
        $dumpfile("singlecycle.vcd");
        $dumpvars;
     end

   // These tasks are used to check if a given test has passed and
   // confirm that all tests passed.
   task passTest;
      input [63:0] actualOut, expectedOut;
      input [`STRLEN*8:0] testType; //[256:0], 8 bits per character,32 characters = 256 bits
      inout [7:0] 	  passed;

      if(actualOut == expectedOut) begin $display ("%s passed", testType); passed = passed + 1; end
      else $display ("%s failed: 0x%x should be 0x%x", testType, actualOut, expectedOut);
   endtask

   task allPassed;
      input [7:0] passed;
      input [7:0] numTests;

      if(passed == numTests) $display ("All tests passed");
      else $display("Some tests failed: %d of %d passed", passed, numTests);
   endtask

   // Inputs
   reg 		  CLK;
   reg		  Reset;
   reg [63:0] 	  startPC;
   reg [7:0] 	  passed;	// tracks how many tests pass 
   reg [15:0] 	  watchdog;	// tracks the clk cycles

   // Outputs
   wire [63:0] 	  MemtoRegOut;
   wire [63:0] 	  currentPC;

   // Instantiate the Unit Under Test (UUT)
   SingleCycleProc uut (
		    .CLK(CLK),
		    .reset(Reset),
		    .startpc(startPC),
		    .currentpc(currentPC),
		    .MemtoRegOut(MemtoRegOut)
		    );

   initial begin
      // Initialize Inputs
      Reset = 0;
      startPC = 0;
      passed = 0;

      // Initialize Watchdog timer
      watchdog = 0;

      // Wait for global reset
      #(1 * `ClockPeriod);

      // Program 1
      #1
        Reset = 1; startPC = 0;
      @(posedge CLK);
      @(negedge CLK);
      @(posedge CLK);
      Reset = 0;

      // ***********************************************************
      // This while loop will continue cycling the processor until the
      // PC reaches the final instruction in the first test.  If the
      // program forms an infinite loop, never reaching the end, the
      // watchdog timer will kick in and kill simulation after 255
      // cycles.
      // ***********************************************************

      while (currentPC < 64'h30) // 48 in decimal, 0x30 is the last address line of the program 
        begin
	   @(posedge CLK);
	   @(negedge CLK);
           $display("CurrentPC:%h",currentPC);
        end
      passTest(MemtoRegOut, 64'hF, "Results of Program 1", passed);

      // ***********************************************************
      // Add your new tests here
      // ***********************************************************

      // Program 2: MOVZ test (starts at 0x34, ends at the LDUR at 0x54)
      #1
        Reset = 1; startPC = 64'h34;
      @(posedge CLK);
      @(negedge CLK);
      @(posedge CLK);
      Reset = 0;

      while (currentPC < 64'h54)
        begin
           @(posedge CLK);
           @(negedge CLK);
           $display("CurrentPC:%h",currentPC);
        end
      passTest(MemtoRegOut, 64'h123456789abcdef0, "Results of Program 2 (MOVZ)", passed);

      // Program 3: MUL test (starts at 0x58, ends at the MUL at 0x60)
      #1
        Reset = 1; startPC = 64'h58;
      @(posedge CLK);
      @(negedge CLK);
      @(posedge CLK);
      Reset = 0;

      while (currentPC < 64'h60)
        begin
           @(posedge CLK);
           @(negedge CLK);
           $display("CurrentPC:%h",currentPC);
        end
      passTest(MemtoRegOut, 64'd42, "Results of Program 3 (MUL)", passed);

      // Program 4: LSL/LSR test (starts at 0x64, ends at the LSR at 0x6C)
      #1
        Reset = 1; startPC = 64'h64;
      @(posedge CLK);
      @(negedge CLK);
      @(posedge CLK);
      Reset = 0;

      while (currentPC < 64'h6C)
        begin
           @(posedge CLK);
           @(negedge CLK);
           $display("CurrentPC:%h",currentPC);
        end
      passTest(MemtoRegOut, 64'd12, "Results of Program 4 (LSL/LSR)", passed);

      // Program 5: CBNZ loop test (starts at 0x70, ends at the ADD at 0x84)
      #1
        Reset = 1; startPC = 64'h70;
      @(posedge CLK);
      @(negedge CLK);
      @(posedge CLK);
      Reset = 0;

      while (currentPC < 64'h84)
        begin
           @(posedge CLK);
           @(negedge CLK);
           $display("CurrentPC:%h",currentPC);
        end
      passTest(MemtoRegOut, 64'd10, "Results of Program 5 (CBNZ)", passed);

      // Done
      allPassed(passed, 5);   // Be sure to change the one to match
      // the number of tests you add.
      $finish;
   end

   // Initialize the clock to be 0
   initial begin
      CLK = 0;
   end

   // The following is correct if clock starts at LOW level at StartTime //
   always begin
      #`HalfClockPeriod CLK = ~CLK; // clock rises
      #`HalfClockPeriod CLK = ~CLK; // clock falls 
      watchdog = watchdog +1;	// one cycle 
   end

   // Kill the simulation if the watchdog hits 255 cycles
   always @*
     if (watchdog == 16'hFF)
       begin
          $display("Watchdog Timer Expired.");
          $finish;
       end


endmodule