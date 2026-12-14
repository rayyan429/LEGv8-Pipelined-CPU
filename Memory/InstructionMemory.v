`timescale 1ns / 1ps
/*
 * Module: InstructionMemory
 *
 * Implements read-only instruction memory
 * 
 */
module InstructionMemory(Data, Address);
   parameter T_rd = 20;
   parameter MemSize = 40;
   
   output [31:0] Data;
   input [63:0]  Address;
   reg [31:0] 	 Data;
   
   /*
    * ECEN 350 Processor Test Functions
    * Texas A&M University
    */
   
   always @ (Address) begin

      case(Address)

	/* Test Program 1:
	 * Program loads constants from the data memory. Uses these constants to test
	 * the following instructions: LDUR, ORR, AND, CBZ, ADD, SUB, STUR and B.
	 * 
	 * Assembly code for test:
	 * 
	 * 0: LDUR X9, [XZR, 0x0]    //Load 1 into x9
	 * 4: LDUR X10, [XZR, 0x8]   //Load a into x10
	 * 8: LDUR X11, [XZR, 0x10]  //Load 5 into x11
	 * C: LDUR X12, [XZR, 0x18]  //Load big constant into x12
	 * 10: LDUR X13, [XZR, 0x20]  //load a 0 into X13
	 * 
	 * 14: ORR X10, X10, X11  //Create mask of 0xf
	 * 18: AND X12, X12, X10  //Mask off low order bits of big constant
	 * 
	 * loop:
	 * 1C: CBZ X12, end  //while X12 is not 0
	 * 20: ADD X13, X13, X9  //Increment counter in X13
	 * 24: SUB X12, X12, X9  //Decrement remainder of big constant in X12
	 * 28: B loop  //Repeat till X12 is 0
	 * 2C: STUR X13, [XZR, 0x20]  //store back the counter value into the memory location 0x20
	 */
	

	63'h000: Data = 32'hF84003E9;
	63'h004: Data = 32'hF84083EA;
	63'h008: Data = 32'hF84103EB;
	63'h00c: Data = 32'hF84183EC;
	63'h010: Data = 32'hF84203ED;
	63'h014: Data = 32'hAA0B014A;
	63'h018: Data = 32'h8A0A018C;
	63'h01c: Data = 32'hB400008C;
	63'h020: Data = 32'h8B0901AD;
	63'h024: Data = 32'hCB09018C;
	63'h028: Data = 32'h17FFFFFD;
	63'h02c: Data = 32'hF80203ED;
	63'h030: Data = 32'hF84203ED;  //One last load to place stored value on memdbus for test checking.




	/* Add code for your tests here */

	/* Test Program 2 (MOVZ test), starts at PC = 0x34:
	 * Builds 0x123456789abcdef0 in X9 from four 16-bit pieces. MOVZ puts one piece
	 * (shifted) in a register and zeroes the rest, so each piece goes into X11 and
	 * is ORed into X9. Then the value is stored to 0x28 and loaded back into X10.
	 *
	 * 34: MOVZ X9,  0xdef0, LSL 0    // X9  = 0x000000000000def0
	 * 38: MOVZ X11, 0x9abc, LSL 16   // X11 = 0x000000009abc0000
	 * 3C: ORR  X9,  X9, X11          // X9  = 0x000000009abcdef0
	 * 40: MOVZ X11, 0x5678, LSL 32   // X11 = 0x0000567800000000
	 * 44: ORR  X9,  X9, X11          // X9  = 0x000056789abcdef0
	 * 48: MOVZ X11, 0x1234, LSL 48   // X11 = 0x1234000000000000
	 * 4C: ORR  X9,  X9, X11          // X9  = 0x123456789abcdef0
	 * 50: STUR X9,  [XZR, 0x28]      // store the constant at address 0x28 so we use XZR and the given offset. WITH XZR DONT NEED TO WORRY ABT A BASE OFFSET FROMTHEOTHER REGISTERS BC XZR HAS LITERALLY 0 inside 
	 * 54: LDUR X10, [XZR, 0x28]      // load it back into X10 (also puts it on MemtoRegOut for the check)
	 */
	63'h034: Data = 32'hD29BDE09;
	63'h038: Data = 32'hD2B3578B;
	63'h03c: Data = 32'hAA0B0129;
	63'h040: Data = 32'hD2CACF0B;
	63'h044: Data = 32'hAA0B0129;
	63'h048: Data = 32'hD2E2468B;
	63'h04c: Data = 32'hAA0B0129;
	63'h050: Data = 32'hF80283E9;
	63'h054: Data = 32'hF84283EA;

	
	/* Test Program 3 (MUL test), starts at PC = 0x58:
	 * 58: MOVZ X9,  #6          // X9  = 6
	 * 5C: MOVZ X10, #7          // X10 = 7
	 * 60: MUL  X11, X9, X10     // X11 = 42 (0x2A), on MemtoRegOut for the check
	 */
	63'h058: Data = 32'hD28000C9;
	63'h05c: Data = 32'hD28000EA;
	63'h060: Data = 32'h9B0A7D2B;

	/* Test Program 4 (LSL/LSR test), starts at PC = 0x64:
	 * 64: MOVZ X9,  #3          // X9  = 3
	 * 68: LSL  X10, X9,  #4     // X10 = 3 << 4 = 48
	 * 6C: LSR  X11, X10, #2     // X11 = 48 >> 2 = 12, on MemtoRegOut for the check
	 */
	63'h064: Data = 32'hD2800069;
	63'h068: Data = 32'hD360112A;
	63'h06c: Data = 32'hD340094B;

	/* Test Program 5 (CBNZ test), starts at PC = 0x70:
	 * 70: MOVZ X9,  #5          // loop counter = 5
	 * 74: MOVZ X10, #0          // total = 0
	 * 78: loop: ADDI X10, X10, #2  // total += 2
	 * 7C: SUBI X9,  X9,  #1     // counter -= 1
	 * 80: CBNZ X9,  loop        // repeat while counter != 0 (offset -2 instructions)
	 * 84: ADD  X11, X10, XZR    // X11 = total = 10, on MemtoRegOut for the check
	 */
	63'h070: Data = 32'hD28000A9;
	63'h074: Data = 32'hD280000A;
	63'h078: Data = 32'h9100094A;
	63'h07c: Data = 32'hD1000529;
	63'h080: Data = 32'hB5FFFFC9;
	63'h084: Data = 32'h8B1F014B;

	/* Test Program 6 (pipeline test, no hazards), starts at PC = 0x88:
	 * Every dependent pair has at least 2 instructions between them (NOPs or
	 * independent work), so the pipeline needs no forwarding or stalling yet.
	 * NOP = ADD XZR, XZR, XZR (8B1F03FF): writes XZR, so it changes nothing.
	 * 88: MOVZ X1,  #6            // X1 = 6
	 * 8C: MOVZ X2,  #7            // X2 = 7
	 * 90: NOP
	 * 94: NOP
	 * 98: MUL  X3,  X1, X2        // X3 = 42   (needs X1, X2)
	 * 9C: LSL  X4,  X1, #4        // X4 = 96   (needs X1)
	 * A0: NOP
	 * A4: NOP
	 * A8: ADD  X5,  X3, X4        // X5 = 138  (needs X3, X4)
	 * AC: NOP
	 * B0: NOP
	 * B4: STUR X5,  [XZR, #0x30]  // mem[0x30] = 138 (needs X5)
	 * B8: LDUR X6,  [XZR, #0x30]  // X6 = 138, read back
	 */
	63'h088: Data = 32'hD28000C1;
	63'h08c: Data = 32'hD28000E2;
	63'h090: Data = 32'h8B1F03FF;
	63'h094: Data = 32'h8B1F03FF;
	63'h098: Data = 32'h9B027C23;
	63'h09c: Data = 32'hD3601024;
	63'h0a0: Data = 32'h8B1F03FF;
	63'h0a4: Data = 32'h8B1F03FF;
	63'h0a8: Data = 32'h8B040065;
	63'h0ac: Data = 32'h8B1F03FF;
	63'h0b0: Data = 32'h8B1F03FF;
	63'h0b4: Data = 32'hF80303E5;
	63'h0b8: Data = 32'hF84303E6;

	/* Program 7: load-use hazards (needs the stall from piece C)
	 * Every load is IMMEDIATELY followed by an instruction that uses its result,
	 * so forwarding alone can't help: the pipeline must wait 1 cycle each time.
	 *
	 * BC: LDUR X1, [XZR, #0]      // X1 = 1
	 * C0: ADD  X2, X1, X1         // X2 = 2    (uses X1 right away -> stall)
	 * C4: LDUR X3, [XZR, #8]      // X3 = 0xA
	 * C8: STUR X3, [XZR, #0x38]   // mem[0x38] = 0xA (store data X3 right away -> stall)
	 * CC: LDUR X4, [XZR, #0x38]   // X4 = 0xA
	 * D0: SUB  X5, X4, X2         // X5 = 8    (uses X4 right away -> stall)
	 */
	63'h0bc: Data = 32'hF84003E1;
	63'h0c0: Data = 32'h8B010022;
	63'h0c4: Data = 32'hF84083E3;
	63'h0c8: Data = 32'hF80383E3;
	63'h0cc: Data = 32'hF84383E4;
	63'h0d0: Data = 32'hCB020085;

	// ---- BENCH START: generated by bench_programs.py, do not edit by hand ----

	/* Program 8 (branch hazards): 0x0D4 - 0x104 */
	63'h0d4: Data = 32'hD2800001;   // MOVZ X1, #0
	63'h0d8: Data = 32'hF80403E1;   // STUR X1, [XZR, #0x40]
	63'h0dc: Data = 32'hF84403E2;   // LDUR X2, [XZR, #0x40]
	63'h0e0: Data = 32'hB4000042;   // CBZ  X2, p8_a
	63'h0e4: Data = 32'hD2800C63;   // MOVZ X3, #99
	63'h0e8: Data = 32'h91000FE4;   // ADDI X4, XZR, #3
	63'h0ec: Data = 32'hD1000484;   // SUBI X4, X4, #1
	63'h0f0: Data = 32'hB5FFFFE4;   // CBNZ X4, p8_loop
	63'h0f4: Data = 32'h91001FE5;   // ADDI X5, XZR, #7
	63'h0f8: Data = 32'h910007E6;   // ADDI X6, XZR, #1
	63'h0fc: Data = 32'hB4000045;   // CBZ  X5, p8_b
	63'h100: Data = 32'h910017E7;   // ADDI X7, XZR, #5
	63'h104: Data = 32'h8B0700A8;   // ADD  X8, X5, X7

	/* Bench A (branch-heavy loops): 0x110 - 0x148 */
	63'h110: Data = 32'h910553E1;   // ADDI X1, XZR, #340
	63'h114: Data = 32'h910007E9;   // ADDI X9, XZR, #1
	63'h118: Data = 32'h8B1F03E3;   // ADD  X3, XZR, XZR
	63'h11c: Data = 32'h8B1F03E5;   // ADD  X5, XZR, XZR
	63'h120: Data = 32'h910023E2;   // ADDI X2, XZR, #8
	63'h124: Data = 32'h8B020063;   // ADD  X3, X3, X2
	63'h128: Data = 32'hD1000442;   // SUBI X2, X2, #1
	63'h12c: Data = 32'hB5FFFFC2;   // CBNZ X2, inner
	63'h130: Data = 32'h8A090024;   // AND  X4, X1, X9
	63'h134: Data = 32'hB4000044;   // CBZ  X4, skip
	63'h138: Data = 32'h910004A5;   // ADDI X5, X5, #1
	63'h13c: Data = 32'hD1000421;   // SUBI X1, X1, #1
	63'h140: Data = 32'hB5FFFF01;   // CBNZ X1, outer
	63'h144: Data = 32'hF80483E3;   // STUR X3, [XZR, #0x48]
	63'h148: Data = 32'hF80503E5;   // STUR X5, [XZR, #0x50]

	/* Bench B (load-heavy array sum): 0x200 - 0x24C */
	63'h200: Data = 32'hD280200A;   // MOVZ X10, #0x100
	63'h204: Data = 32'h910083EB;   // ADDI X11, XZR, #32
	63'h208: Data = 32'h910007EC;   // ADDI X12, XZR, #1
	63'h20c: Data = 32'hF800014C;   // STUR X12, [X10, #0]
	63'h210: Data = 32'h91000D8C;   // ADDI X12, X12, #3
	63'h214: Data = 32'h9100214A;   // ADDI X10, X10, #8
	63'h218: Data = 32'hD100056B;   // SUBI X11, X11, #1
	63'h21c: Data = 32'hB5FFFF8B;   // CBNZ X11, fill
	63'h220: Data = 32'h9100F3ED;   // ADDI X13, XZR, #60
	63'h224: Data = 32'h8B1F03EE;   // ADD  X14, XZR, XZR
	63'h228: Data = 32'hD280200A;   // MOVZ X10, #0x100
	63'h22c: Data = 32'h910083EB;   // ADDI X11, XZR, #32
	63'h230: Data = 32'hF840014F;   // LDUR X15, [X10, #0]
	63'h234: Data = 32'h8B0F01CE;   // ADD  X14, X14, X15
	63'h238: Data = 32'h9100214A;   // ADDI X10, X10, #8
	63'h23c: Data = 32'hD100056B;   // SUBI X11, X11, #1
	63'h240: Data = 32'hB5FFFF8B;   // CBNZ X11, sum
	63'h244: Data = 32'hD10005AD;   // SUBI X13, X13, #1
	63'h248: Data = 32'hB5FFFF0D;   // CBNZ X13, pass
	63'h24c: Data = 32'hF80583EE;   // STUR X14, [XZR, #0x58]

	/* Bench C (mixed dot product): 0x2B0 - 0x31C */
	63'h2b0: Data = 32'hD280200A;   // MOVZ X10, #0x100
	63'h2b4: Data = 32'h910043EB;   // ADDI X11, XZR, #16
	63'h2b8: Data = 32'h91000BEC;   // ADDI X12, XZR, #2
	63'h2bc: Data = 32'hF800014C;   // STUR X12, [X10, #0]
	63'h2c0: Data = 32'h91001590;   // ADDI X16, X12, #5
	63'h2c4: Data = 32'hF8080150;   // STUR X16, [X10, #0x80]
	63'h2c8: Data = 32'h9100058C;   // ADDI X12, X12, #1
	63'h2cc: Data = 32'h9100214A;   // ADDI X10, X10, #8
	63'h2d0: Data = 32'hD100056B;   // SUBI X11, X11, #1
	63'h2d4: Data = 32'hB5FFFF4B;   // CBNZ X11, fill2
	63'h2d8: Data = 32'h910113ED;   // ADDI X13, XZR, #68
	63'h2dc: Data = 32'h8B1F03F4;   // ADD  X20, XZR, XZR
	63'h2e0: Data = 32'h8B1F03F5;   // ADD  X21, XZR, XZR
	63'h2e4: Data = 32'hD280200A;   // MOVZ X10, #0x100
	63'h2e8: Data = 32'h910043EB;   // ADDI X11, XZR, #16
	63'h2ec: Data = 32'hF8400141;   // LDUR X1, [X10, #0]
	63'h2f0: Data = 32'hF8480142;   // LDUR X2, [X10, #0x80]
	63'h2f4: Data = 32'h9B027C23;   // MUL  X3, X1, X2
	63'h2f8: Data = 32'h8B030294;   // ADD  X20, X20, X3
	63'h2fc: Data = 32'hD3400464;   // LSR  X4, X3, #1
	63'h300: Data = 32'hAA0402B5;   // ORR  X21, X21, X4
	63'h304: Data = 32'h9100214A;   // ADDI X10, X10, #8
	63'h308: Data = 32'hD100056B;   // SUBI X11, X11, #1
	63'h30c: Data = 32'hB5FFFF0B;   // CBNZ X11, dot
	63'h310: Data = 32'hD10005AD;   // SUBI X13, X13, #1
	63'h314: Data = 32'hB5FFFE8D;   // CBNZ X13, dpass
	63'h318: Data = 32'hF80603F4;   // STUR X20, [XZR, #0x60]
	63'h31c: Data = 32'hF80683F5;   // STUR X21, [XZR, #0x68]

	/* Bench D (load-use, linked list): 0x380 - 0x3D0 */
	63'h380: Data = 32'hD280400A;   // MOVZ X10, #0x200
	63'h384: Data = 32'h910043EB;   // ADDI X11, XZR, #16
	63'h388: Data = 32'h910007EC;   // ADDI X12, XZR, #1
	63'h38c: Data = 32'h9100414D;   // ADDI X13, X10, #16
	63'h390: Data = 32'hF800014D;   // STUR X13, [X10, #0]
	63'h394: Data = 32'hF800814C;   // STUR X12, [X10, #8]
	63'h398: Data = 32'h9100058C;   // ADDI X12, X12, #1
	63'h39c: Data = 32'h9100414A;   // ADDI X10, X10, #16
	63'h3a0: Data = 32'hD100056B;   // SUBI X11, X11, #1
	63'h3a4: Data = 32'hB5FFFF4B;   // CBNZ X11, build
	63'h3a8: Data = 32'hD280400D;   // MOVZ X13, #0x200
	63'h3ac: Data = 32'hF81F014D;   // STUR X13, [X10, #-16]
	63'h3b0: Data = 32'hD2804001;   // MOVZ X1, #0x200
	63'h3b4: Data = 32'h911F43E4;   // ADDI X4, XZR, #2000
	63'h3b8: Data = 32'h8B1F03E3;   // ADD  X3, XZR, XZR
	63'h3bc: Data = 32'hF8400021;   // LDUR X1, [X1, #0]
	63'h3c0: Data = 32'hF8408022;   // LDUR X2, [X1, #8]
	63'h3c4: Data = 32'h8B020063;   // ADD  X3, X3, X2
	63'h3c8: Data = 32'hD1000484;   // SUBI X4, X4, #1
	63'h3cc: Data = 32'hB5FFFF84;   // CBNZ X4, chase
	63'h3d0: Data = 32'hF80703E3;   // STUR X3, [XZR, #0x70]
	// ---- BENCH END ----

	default: Data = 32'hXXXXXXXX;
      endcase
   end
endmodule