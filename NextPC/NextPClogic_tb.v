module NextPClogic_tb;

    // Declarations
    wire [63:0] NextPC;           
    reg  [63:0] CurrentPC;       
    reg  [63:0] SignExtImm64;
    reg         Branch;
    reg         ALUZero;
    reg         Uncondbranch;
    reg         BranchNotZero;   // 0 = CBZ, 1 = CBNZ

    reg  [63:0] expNextPC;      
    integer     i;                // which combination of the three control inputs
    integer     errors;           // number of failed checks

    // Instance: design under test
    NextPClogic dut (
        .NextPC(NextPC),
        .CurrentPC(CurrentPC),
        .SignExtImm64(SignExtImm64),
        .Branch(Branch),
        .ALUZero(ALUZero),
        .Uncondbranch(Uncondbranch),
        .BranchNotZero(BranchNotZero)
    );

    initial begin
        $dumpfile("NextPC.vcd");
        $dumpvars(0,NextPClogic_tb);
        errors = 0;

        // all 16 combinations of BranchNotZero, Branch, ALUZero, Uncondbranch
        for (i = 0; i < 16; i = i + 1) begin
            BranchNotZero = i[3]; // highest bit
            Branch        = i[2];
            ALUZero       = i[1];
            Uncondbranch  = i[0]; // lowest bit

            // 10 random (CurrentPC, SignExtImm64) pairs for each combination
            repeat (10) begin
                CurrentPC    = {$random, $random};
                SignExtImm64 = {$random, $random};
                // expected NextPC, worked out BEFORE the wait so it lines up with NextPC in the waveform
                if (Uncondbranch)                  expNextPC = CurrentPC + SignExtImm64;  // B: always taken
                else if (Branch && !BranchNotZero && ALUZero)  expNextPC = CurrentPC + SignExtImm64;  // CBZ taken (value is 0)
                else if (Branch &&  BranchNotZero && !ALUZero) expNextPC = CurrentPC + SignExtImm64;  // CBNZ taken (value is not 0)
                else                               expNextPC = CurrentPC + 64'd4;         // next instruction

                #10;                                   // let the logic settle

                if (NextPC !== expNextPC) begin
                    errors = errors + 1;
                    $display("Error: BNZ=%b Branch=%b ALUZero=%b Uncondbranch=%b CurrentPC=%h SignExtImm64=%h NextPC=%h expected=%h",
                             BranchNotZero, Branch, ALUZero, Uncondbranch, CurrentPC, SignExtImm64, NextPC, expNextPC);
                end
            end
        end

        if (errors == 0) $display("All tests done: no errors");
        else             $display("All tests done: %0d errors", errors);
        $finish;
    end
endmodule