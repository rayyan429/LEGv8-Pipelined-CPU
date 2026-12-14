module SignExtender_tb; 
    // Declarations
    wire [63:0] out;
    reg [25:0] instruction;
    reg [2:0] sign;          // widened to 3 bits to match SignOp
    reg [63:0] expected;
    integer errors = 0;
    
    // Instance: design-under test
    // Module we are testing 
    SignExtender dut (
        .SignExOut(out),
        .Instruction(instruction),
        .SignOp(sign)
    );
    
    // create dumpfile
    initial begin
        $dumpfile("signext.vcd");
        $dumpvars(0,SignExtender_tb); // 0 is for module and everything under it
        
        sign = 3'b000; // I-type
        repeat (100) begin
            instruction = $random;
            #10; 
            expected = instruction[21:10]; // 12-BIT SLICE gets zero extended automatically 
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end
        
        sign = 3'b001; // D-type
        repeat (100) begin
            instruction = $random;
            #10;
            expected = $signed(instruction[20:12]);
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end
        
        sign = 3'b010; // CB-type
        repeat (100) begin
            instruction = $random;
            #10;
            expected = $signed(instruction[23:5]);
            expected = expected * 4;
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end
        
        sign = 3'b011; // B-type
        repeat (100) begin
            instruction = $random;
            #10;
            expected = $signed(instruction[25:0]);
            expected = expected * 4;
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end
        sign = 3'b100; // MOVZ: 16-bit immediate shifted left by hw*16
        repeat (100) begin
            instruction = $random;
            #10;
            expected = {48'b0, instruction[20:5]} << (instruction[22:21] * 16);
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end

        sign = 3'b101; // shamt: 6-bit shift amount for LSL/LSR, zero-extended
        repeat (100) begin
            instruction = $random;
            #10;
            expected = instruction[15:10];
            if (out !== expected) begin
                errors = errors + 1;
                $display("Error: sign=%b instruction=%h out=%h expected=%h",
                sign, instruction, out, expected);
            end
        end

        if (errors == 0) $display("All tests passed");
        else             $display("%0d errors", errors);
        $finish;
    end
    endmodule