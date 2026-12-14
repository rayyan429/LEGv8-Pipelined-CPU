module SC_Control_tb;

    // Declarations
    reg  [10:0] opcode;                          // driven by this testbench
    wire        Reg2Loc, ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite, Branch, Uncondbranch;
    wire [3:0]  ALUOp;
    wire [2:0]  SignOp;

    // All outputs in one vector, in the same column order as the truth table
    wire [14:0] actual = {SignOp, Reg2Loc, Branch, Uncondbranch, MemRead, ALUOp, MemtoReg, MemWrite, ALUSrc, RegWrite};

    integer i;
    integer tests  = 0;
    integer errors = 0;
    reg [10:0] rnd;

    // Instance: design under test
    SC_Control dut (
        .Reg2Loc(Reg2Loc), .ALUSrc(ALUSrc), .MemtoReg(MemtoReg), .RegWrite(RegWrite),
        .MemRead(MemRead), .MemWrite(MemWrite), .Branch(Branch), .Uncondbranch(Uncondbranch),
        .ALUOp(ALUOp), .SignOp(SignOp), .opcode(opcode)
    );

    // 1 if the opcode is one of the supported instructions (patterns typed here independently of the DUT)
    function supported;
        input [10:0] op;
        casez (op)
            11'b11111000010, 11'b11111000000,                  // LDUR, STUR
            11'b10001011000, 11'b1101000100?,                  // ADD, SUB (immediate)
            11'b11001011000, 11'b1001000100?,                  // SUB (register), ADD (immediate)
            11'b10001010000, 11'b10101010000,                  // AND, ORR
            11'b10011011000,                                   // MUL
            11'b11010011011, 11'b11010011010,                  // LSL, LSR
            11'b110100101??,                                   // MOVZ
            11'b10110100???, 11'b10110101???,                  // CBZ, CBNZ
            11'b000101?????:                  supported = 1;   // B
            default:                          supported = 0;
        endcase
    endfunction

    // Apply one opcode, wait, compare all 15 outputs with the expected row (an x in expected = don't care)
    task check;
        input [10:0] op;
        input [14:0] expected;
        input [79:0] name;
        integer b;
        reg bad;
        begin
            opcode = op;
            #10;
            bad = 0;
            for (b = 0; b < 15; b = b + 1)
                if (expected[b] !== 1'bx && actual[b] !== expected[b]) bad = 1;
            tests = tests + 1;
            if (bad) begin
                errors = errors + 1;
                $display("Error: %0s opcode=%b got=%b expected=%b", name, op, actual, expected);
            end
            else
                $display("PASS %0s opcode=%b", name, op);
        end
    endtask

    initial begin
        $dumpfile("SC_Control.vcd");
        $dumpvars(0, SC_Control_tb);

        // Expected rows: {SignOp, Reg2Loc, Branch, Uncondbranch, MemRead, ALUOp, MemtoReg, MemWrite, ALUSrc, RegWrite}

        // ---- instructions with no don't-care opcode bits ----
        check(11'b11111000010, 15'b001_x_0_0_1_0010_1_0_1_1, "LDUR"); // full ctrl values put together 
        check(11'b11111000000, 15'b001_1_0_0_0_0010_x_1_1_0, "STUR");
        check(11'b10001011000, 15'bxxx_0_0_0_0_0010_0_0_0_1, "ADD");
        check(11'b10001010000, 15'bxxx_0_0_0_0_0000_0_0_0_1, "AND");
        check(11'b10101010000, 15'bxxx_0_0_0_0_0001_0_0_0_1, "ORR");
        check(11'b11001011000, 15'bxxx_0_0_0_0_0011_0_0_0_1, "SUBREG");
        check(11'b10011011000, 15'bxxx_0_0_0_0_0100_0_0_0_1, "MUL");
        check(11'b11010011011, 15'b101_x_0_0_0_0110_0_0_1_1, "LSL");
        check(11'b11010011010, 15'b101_x_0_0_0_0111_0_0_1_1, "LSR");

        // ---- instructions with don't-care opcode bits: try every value of the ? bits ---- 					// 2 ^ (number of DOnt cares) 
        for (i = 0; i < 2; i = i + 1)                                         // SUB immediate: 1 don't-care bit
            check({10'b1101000100, i[0]},   15'b000_x_0_0_0_0011_0_0_1_1, "SUBIMM");
        for (i = 0; i < 2; i = i + 1)                                         // ADD immediate: 1 don't-care bit
            check({10'b1001000100, i[0]},   15'b000_x_0_0_0_0010_0_0_1_1, "ADDIMM");
        for (i = 0; i < 8; i = i + 1)                                         // CBZ: 3 don't-care bits
            check({8'b10110100, i[2:0]},    15'b010_1_1_0_0_0101_x_0_0_0, "CBZ");
        for (i = 0; i < 8; i = i + 1)                                         // CBNZ: 3 don't-care bits
            check({8'b10110101, i[2:0]},    15'b010_1_1_0_0_0101_x_0_0_0, "CBNZ");
        for (i = 0; i < 4; i = i + 1)                                         // MOVZ: 2 don't-care bits (hw)
            check({9'b110100101, i[1:0]},   15'b100_x_0_0_0_0101_0_0_1_1, "MOVZ");
        for (i = 0; i < 32; i = i + 1)                                        // B: 5 don't-care bits
            check({6'b000101, i[4:0]},      15'b011_x_0_1_0_xxxx_x_0_x_0, "B");

        // ---- 10 random opcodes that are NOT supported: every control bit must be 0 ----
        repeat (10) begin
            rnd = $random; 		// picks random opcode 
            while (supported(rnd)) rnd = $random;		// if random opcode supported, pick again, KEEP LOOPING TILL SUPPORTED = 0
            check(rnd, 15'b0, "undefined");			// compares the random opcode to this expected all 0's and should pass undefined 
        end

// We generate a random opcode. While that opcode is supported, we generate another one, 
// and the moment it isn't supported, we exit the loop. 
// Then we use check to compare the 14 control bits against the expected value of 0, since an unsupported opcode should turn everything off. 
// If they match, the test passes quietly. If they don't, it prints the "undefined" label as part of the failure message.


        $display("=== %0d tests, %0d errors ===", tests, errors);
        if (errors == 0) $display("RESULT: ALL TESTS PASSED");
        else             $display("RESULT: FAILED");
        $finish;
    end

endmodule