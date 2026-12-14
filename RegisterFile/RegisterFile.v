`timescale 1ns / 1ps
`default_nettype none
module RegisterFile(
    output wire [63:0] BusA,
    output wire [63:0] BusB,
    input  wire [63:0] BusW,
    input  wire [4:0]  RA, // ReadReg1
    input  wire [4:0]  RB, // ReadReg2
    input  wire [4:0]  RW, // Write address 
    input  wire        RegWr,
    input  wire        Clk
);

    // 32 registers x 64 bits each — matches the ARMv8 ISA (M = 32, N = 64)
    reg [63:0] regs [0:31];
    // internal read results, driven combinationally
    reg [63:0] readA, readB;

    // ---- READ: combinational, blocking assignments ----
    always @(*) begin
        readA = (RA == 5'd31) ? 64'd0 : regs[RA];   // register 31 is XZR, always reads 0. if the address is 31, output 0; otherwise output the stored register.
        readB = (RB == 5'd31) ? 64'd0 : regs[RB];
    end

    // ---- OUTPUT: #3 delay to prevent shoot-through in simulation ----
    assign #3 BusA = readA;
    assign #3 BusB = readB;
    // ---- WRITE: synchronous, non-blocking assignment ----
    always @(posedge Clk) begin
        if (RegWr && (RW != 5'd31))                 /// if writing is enabled AND the destination
                                                    ///isn't XZR,
                                                    // store BusW into the register at address RW (write address)
            regs[RW] <= BusW;
    end
endmodule
					