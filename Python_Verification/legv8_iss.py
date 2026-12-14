#!/usr/bin/env python3


"""
legv8_iss.py - LEGv8 instruction-set simulator (the "golden model").

Runs the same program as the Verilog CPU, one instruction at a time, written
straight from the ISA definition (not from the Verilog). Every instruction that
changes state produces one "commit" line:

The Verilog trace testbench prints the exact same format, so the two can be
compared line by line (see verify.py).

"""


import argparse		# reading command line options
import re

MASK64 = (1 << 64) - 1	# python numbers have unlimited size, we need to capture how hardware behaves (overflow)
		# 1 << 64 is a 1 followed by 64 zeros; subtracting 1 turns it into 64 ones (0xFFFF...F)


def sign_ext(value, bits):
    """Sign-extend a `bits`-wide value to a Python int."""
    sign = 1 << (bits - 1)					# 1x2^(bits-1)
    return (value & (sign - 1)) - (value & sign)		# That's why sign_ext uses it twice, with two different masks:		value & (sign - 1) keeps only the lower bits 5, the positive part
								# value & sign keeps only the top bit 8, the part that should count as negative

def field(word, hi, lo):
    """Bits [hi:lo] of a 32-bit instruction word."""
    return (word >> lo) & ((1 << (hi - lo + 1)) - 1) # hi -l0 + 1   is how wide the field is 






# --------------------------------------------------------------------------
# Loading the program and data straight from the Verilog source files
# --------------------------------------------------------------------------
def load_instructions(path):
    """Read `63'hADDR: Data = 32'hWORD;` lines from InstructionMemory.v."""
    imem = {}       # dictionary {address: instruction}, filled in below

    # Regex for lines like:  63'h078: Data = 32'h9100094A;
    #   63'h               literal text
    #   ([0-9a-fA-F]+)     group 1: hex address    (e.g. 078)
    #   \s*:\s*            colon, any spaces around it
    #   Data\s*=\s*        literal "Data =", any spacing
    #   32'h               literal text
    #   ([0-9a-fA-F]+)     group 2: hex instruction (e.g. 9100094A)
    pattern = re.compile(r"63'h([0-9a-fA-F]+)\s*:\s*Data\s*=\s*32'h([0-9a-fA-F]+)")

    with open(path) as f:                      # open the file; auto-closes at the end
        for line in f:                         # one line at a time
            code = line.split("//")[0]         # drop everything after // (comments)
            m = pattern.search(code)           # look for an instruction line; None if not found
            if m:                              # only lines that matched
                # group 1 -> address, group 2 -> instruction; int(..., 16) = read as hex
                imem[int(m.group(1), 16)] = int(m.group(2), 16)
    return imem





def load_data(path):
    """Read `initset(64'hADDR, 64'hDATA);` lines from DataMemory.v."""
    dmem = {}
    pattern = re.compile(r"initset\(\s*64'h([0-9a-fA-F_]+)\s*,\s*64'h([0-9a-fA-F_]+)\s*\)")
    with open(path) as f:
        for line in f:
            code = line.split("//")[0]
            m = pattern.search(code)
            if m:
                addr = int(m.group(1).replace("_", ""), 16)
                data = int(m.group(2).replace("_", ""), 16)
                for i in range(8):                       # big-endian, like DataMemory.v
                    dmem[addr + i] = (data >> (56 - 8 * i)) & 0xFF
    return dmem


# --------------------------------------------------------------------------
# The CPU model
# --------------------------------------------------------------------------
class LEGv8:
    def __init__(self, imem, dmem):
        self.imem = imem
        self.dmem = dict(dmem)
        self.x = [0] * 32          # X0..X30; X31 = XZR always reads 0
        self.pc = 0

    # registers -----------------------------------------------------------
    def read(self, r):
        return 0 if r == 31 else self.x[r]

    def write(self, r, value):
        if r != 31:                # writes to XZR are dropped
            self.x[r] = value & MASK64
            return (r, self.x[r])
        return None

    # memory (big-endian, 8 bytes) ----------------------------------------
    def load64(self, addr):
        value = 0
        for i in range(8):
            value = (value << 8) | self.dmem.get(addr + i, 0)
        return value

    def store64(self, addr, value):
        for i in range(8):
            self.dmem[addr + i] = (value >> (56 - 8 * i)) & 0xFF

    # one instruction -------------------------------------------------------
    def step(self):
        """Execute the instruction at PC. Returns (disassembly, commit line or None)."""
        pc = self.pc
        if pc not in self.imem:
            raise RuntimeError(f"no instruction at PC=0x{pc:x}")
        w = self.imem[pc]
        rd, rn, rm = field(w, 4, 0), field(w, 9, 5), field(w, 20, 16)
        op11 = field(w, 31, 21)
        next_pc = pc + 4
        wrote = None               # (reg, value) or ("MEM", addr, value)

        if op11 == 0b11111000010:                                  # LDUR
            addr = (self.read(rn) + sign_ext(field(w, 20, 12), 9)) & MASK64
            wrote = self.write(rd, self.load64(addr))
            asm = f"LDUR X{rd}, [X{rn}, #{sign_ext(field(w, 20, 12), 9)}]"
        elif op11 == 0b11111000000:                                # STUR
            addr = (self.read(rn) + sign_ext(field(w, 20, 12), 9)) & MASK64
            self.store64(addr, self.read(rd))
            wrote = ("MEM", addr, self.read(rd))
            asm = f"STUR X{rd}, [X{rn}, #{sign_ext(field(w, 20, 12), 9)}]"
        elif op11 in (0b10001011000, 0b11001011000, 0b10001010000,
                      0b10101010000, 0b10011011000):               # R-format ALU
            a, b = self.read(rn), self.read(rm)
            name, result = {
                0b10001011000: ("ADD", a + b),
                0b11001011000: ("SUB", a - b),
                0b10001010000: ("AND", a & b),
                0b10101010000: ("ORR", a | b),
                0b10011011000: ("MUL", a * b),     # keeps the low 64 bits
            }[op11]
            wrote = self.write(rd, result)
            asm = f"{name} X{rd}, X{rn}, X{rm}"
        elif op11 >> 1 in (0b1001000100, 0b1101000100):            # ADDI / SUBI
            imm = field(w, 21, 10)
            if op11 >> 1 == 0b1001000100:
                wrote, asm = self.write(rd, self.read(rn) + imm), f"ADDI X{rd}, X{rn}, #{imm}"
            else:
                wrote, asm = self.write(rd, self.read(rn) - imm), f"SUBI X{rd}, X{rn}, #{imm}"
        elif op11 >> 2 == 0b110100101:                             # MOVZ
            hw, imm = field(w, 22, 21), field(w, 20, 5)
            wrote = self.write(rd, imm << (16 * hw))
            asm = f"MOVZ X{rd}, #0x{imm:x}, LSL {16 * hw}"
        elif op11 in (0b11010011011, 0b11010011010):               # LSL / LSR
            sh = field(w, 15, 10)
            if op11 == 0b11010011011:
                wrote, asm = self.write(rd, self.read(rn) << sh), f"LSL X{rd}, X{rn}, #{sh}"
            else:
                wrote, asm = self.write(rd, self.read(rn) >> sh), f"LSR X{rd}, X{rn}, #{sh}"
        elif op11 >> 3 in (0b10110100, 0b10110101):                # CBZ / CBNZ
            offset = sign_ext(field(w, 23, 5), 19) * 4
            is_zero = self.read(rd) == 0
            cbnz = op11 >> 3 == 0b10110101
            if is_zero != cbnz:                                    # CBZ: zero, CBNZ: not zero
                next_pc = (pc + offset) & MASK64
            asm = f"{'CBNZ' if cbnz else 'CBZ'} X{rd}, #{offset:+d}"
        elif op11 >> 5 == 0b000101:                                # B
            offset = sign_ext(field(w, 25, 0), 26) * 4
            next_pc = (pc + offset) & MASK64
            asm = f"B #{offset:+d}"
        else:
            raise RuntimeError(f"unsupported instruction 0x{w:08x} at PC=0x{pc:x}")

        self.pc = next_pc
        commit = None
        if wrote is not None:
            if wrote[0] == "MEM":
                commit = f"PC={pc:016x} INST={w:08x} MEM[{wrote[1]:016x}]={wrote[2]:016x}"
            else:
                commit = f"PC={pc:016x} INST={w:08x} X{wrote[0]}={wrote[1]:016x}"
        return asm, commit

    def run(self, start, stop, max_steps=1000):
        """Run from `start` until the instruction at `stop` has executed."""
        self.pc = start
        log = []
        for _ in range(max_steps):
            pc = self.pc
            asm, commit = self.step()
            log.append((pc, asm, commit))
            if pc == stop:
                return log
        raise RuntimeError(f"did not reach PC=0x{stop:x} within {max_steps} instructions")


def main():
    p = argparse.ArgumentParser(description="LEGv8 instruction-set simulator")
    p.add_argument("--start", type=lambda s: int(s, 0), required=True)
    p.add_argument("--stop", type=lambda s: int(s, 0), required=True)
    p.add_argument("--imem", default=None, help="default: Memory/InstructionMemory.v")
    p.add_argument("--dmem", default=None, help="default: Memory/DataMemory.v")
    p.add_argument("--verbose", action="store_true", help="show every instruction with disassembly")
    args = p.parse_args()
    from paths import src                      # finds the files in the repo's Memory/ folder
    args.imem = args.imem or src("InstructionMemory.v")
    args.dmem = args.dmem or src("DataMemory.v")

    cpu = LEGv8(load_instructions(args.imem), load_data(args.dmem))
    for pc, asm, commit in cpu.run(args.start, args.stop):
        if args.verbose:
            print(f"{pc:04x}: {asm:<28} {commit or ''}")
        elif commit:
            print(commit)


if __name__ == "__main__":
    main()