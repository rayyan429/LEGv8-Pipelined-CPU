module ALU_tb; 
    // Declarations
    wire [63:0] BusW;
    wire Zero;
    reg [63:0] BusA;
    reg [63:0] BusB;
    reg [3:0] ALUCtrl;
    reg [63:0] expW;	// expected answer testbench works out  
    reg [63:0] ra, rb;
    reg expZero;	// expected answer testbench works out  
    integer errors;
    
    // Instance: design-under test
    // Module we are testing 
    ALU dut (
        .BusW(BusW),
        .BusA(BusA),
        .BusB(BusB),
        .ALUCtrl(ALUCtrl),
        .Zero(Zero)
    );
    
    
    task check;
        input [63:0] a;
        input [63:0] b;
        input [3:0]  ctrl;
        begin
            BusA    = a;
            BusB    = b;
            ALUCtrl = ctrl;

            // expected BusW, using the code-to-operation table from the prelab
            // (worked out BEFORE the wait, so expW lines up with BusW in the waveform)
            case (ctrl)
                4'b0000: expW = a & b;             // AND
                4'b0001: expW = a | b;             // OR
                4'b0010: expW = a + b;             // ADD
                4'b0011: expW = a - b;             // SUB
                4'b0100: expW = a * b;             // MUL (low 64 bits)
                4'b0101: expW = b;                 // PassB
                4'b0110: expW = a << b[5:0];       // LSL (shift amount = low 6 bits)
                4'b0111: expW = a >> b[5:0];       // LSR (logical, fills with 0s)
                default: expW = 64'b0;             
            endcase

            // expected Zero, from the expected result (not from the ALU's BusW)
            expZero = (expW == 64'b0);

            #10;           	// ALU uses new inputs, doesn't respond in the same instant as when we change inputs

            // compare both outputs; !== also catches x values
            if (BusW !== expW || Zero !== expZero) begin		// BusW is in the ALU module itself 
                errors = errors + 1;
                $display("Error: ctrl=%b a=%h b=%h BusW=%h expW=%h Zero=%b expZero=%b",
                         ctrl, a, b, BusW, expW, Zero, expZero);
            end
        end
    endtask
    
    task all_funcs;
        input [63:0] a;
        input [63:0] b;
        begin
            check(a, b, 4'b0000);   // AND
            check(a, b, 4'b0001);   // OR
            check(a, b, 4'b0010);   // ADD
            check(a, b, 4'b0011);   // SUB
            check(a, b, 4'b0100);   // MUL
            check(a, b, 4'b0101);   // PassB
            check(a, b, 4'b0110);   // LSL
            check(a, b, 4'b0111);   // LSR
        end
    endtask
    
    // create dumpfile
    initial begin
        $dumpfile("ALU.vcd");
        $dumpvars(0,ALU_tb); 
        errors = 0;
        repeat (100) begin
            ra = {$random,$random};
            rb = {$random,$random};
            all_funcs(ra,rb);
        end
        all_funcs(64'h0, 64'h0); // 0 and 0					// ZERO = 1 
        all_funcs(64'h0, 64'hFFFFFFFFFFFFFFFF); // 0 and 1			// ZERO = 0
        all_funcs(64'hFFFFFFFFFFFFFFFF, 64'h0); // 1 and 0			// ZERO= 0
        all_funcs(64'hFFFFFFFFFFFFFFFF, 64'hFFFFFFFFFFFFFFFF); // 1 and 1
        
        check(64'hFFFFFFFFFFFFFFFF, 64'd1, 4'b0010);  // OVERFLOW, WRAPS AROUND TO 0 

        // ---- MUL edge cases ----
        check(64'd6, 64'd7, 4'b0100);                          // 6 * 7 = 42
        check(64'hFFFFFFFFFFFFFFFF, 64'hFFFFFFFFFFFFFFFF, 4'b0100); // (-1) * (-1) = 1
        check(64'h0000000100000000, 64'h0000000100000000, 4'b0100); // 2^32 * 2^32 = 2^64, low 64 bits = 0 (Zero = 1)

        // ---- shift edge cases ----
        check(64'h1, 64'd0,  4'b0110);                         // LSL by 0: unchanged
        check(64'h1, 64'd63, 4'b0110);                         // LSL by 63: 0x8000000000000000
        check(64'h8000000000000000, 64'd63, 4'b0111);          // LSR by 63: 1 (no sign fill)
        check(64'hFFFFFFFFFFFFFFFF, 64'd4, 4'b0111);           // LSR fills with 0s: 0x0FFFFFFFFFFFFFFF
        check(64'h1, 64'hFFFFFFFFFFFFFF04, 4'b0110);           // only BusB[5:0] counts: shift by 4 = 0x10
        if (errors == 0)
            $display("All tests done: no errors!");
        else
            $display("Errors found: %0d errors",errors);
        $finish;
    end
    endmodule