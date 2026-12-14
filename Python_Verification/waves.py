# waves.py - makes every waveform: the 5 unit testbenches + 3 pipeline programs
#
#   python3 waves.py              -> all 8
#   python3 waves.py alu          -> just one (alu, control, nextpc, registerfile, signext,
#                                    forwarding, load_use_stall, branch_prediction)
#   python3 waves.py alu open     -> make it, then open it in GTKWave
#
# For each one it writes <name>.vcd (the waveform) and <name>.gtkw (a GTKWave layout
# with the right signals already added) into Waveforms/unit/ or Waveforms/pipeline/.
# Open one with:  gtkwave Waveforms/unit/alu.gtkw

import subprocess
import sys
from paths import ROOT, src

UNIT = ROOT / "Waveforms" / "unit"
PIPE = ROOT / "Waveforms" / "pipeline"
PIPE_FILES = ["PipelinedWave_tb.v", "PipelinedProc.v", "SingleCycleControl.v", "ALU.v",
              "SignExtender.v", "RegisterFile.v", "InstructionMemory.v", "DataMemory.v"]

# Signals: "name" or "name[hi:lo]", then a display format: b = binary, h = hex, d = decimal.
# Each entry: name, folder, testbench module, source files, .vcd the testbench writes,
#             extra vvp arguments, signals, what it shows
WAVES = [
    # ---------------- unit testbenches ----------------
    ("alu", UNIT, "ALU_tb", ["ALU.v", "ALU_tb.v"], "ALU.vcd", [],
     [("ALUCtrl[3:0]", "b"), ("BusA[63:0]", "h"), ("BusB[63:0]", "h"), ("BusW[63:0]", "h"),
      ("expW[63:0]", "h"), ("Zero", "b")],
     "ALU: every operation (AND, ORR, ADD, SUB, MUL, PassB, LSL, LSR); BusW matches expW"),

    ("control", UNIT, "SC_Control_tb", ["SingleCycleControl.v", "SingleCycleControl_tb.v"], "SC_Control.vcd", [],
     [("opcode[10:0]", "b"), ("Reg2Loc", "b"), ("ALUSrc", "b"), ("MemtoReg", "b"), ("RegWrite", "b"),
      ("MemRead", "b"), ("MemWrite", "b"), ("Branch", "b"), ("Uncondbranch", "b"),
      ("ALUOp[3:0]", "b"), ("SignOp[2:0]", "b")],
     "Control unit: each opcode and the control signals it sets"),

    ("nextpc", UNIT, "NextPClogic_tb", ["NextPClogic.v", "NextPClogic_tb.v"], "NextPC.vcd", [],
     [("CurrentPC[63:0]", "h"), ("SignExtImm64[63:0]", "h"), ("Branch", "b"), ("ALUZero", "b"),
      ("BranchNotZero", "b"), ("Uncondbranch", "b"), ("NextPC[63:0]", "h"), ("expNextPC[63:0]", "h")],
     "NextPC: PC + 4 vs. branch target for CBZ, CBNZ and B"),

    ("registerfile", UNIT, "RegisterFile_tb", ["RegisterFile.v", "RegisterFile_tb.v"], "RegisterFile.vcd", [],
     [("Clk", "b"), ("RegWr", "b"), ("RW[4:0]", "d"), ("BusW[63:0]", "h"),
      ("RA[4:0]", "d"), ("BusA[63:0]", "h"), ("RB[4:0]", "d"), ("BusB[63:0]", "h")],
     "Register file: writes on the clock edge, reads right away, X31 always reads 0"),

    ("signext", UNIT, "SignExtender_tb", ["SignExtender.v", "SignExtender_tb.v"], "signext.vcd", [],
     [("sign[2:0]", "b"), ("instruction[25:0]", "h"), ("out[63:0]", "h"), ("expected[63:0]", "h")],
     "Sign extender: I, D, CB, B, MOVZ and shift-amount immediates"),

    # ---------------- pipeline (final CPU, D3) ----------------
    ("forwarding", PIPE, "PipelinedWave_tb", PIPE_FILES, "forwarding.vcd",
     ["+start=58", "+stop=60", "+vcd=forwarding.vcd"],
     [("uut.CLK", "b"), ("uut.IFID_instruction[31:0]", "h"), ("uut.IDEX_instruction[31:0]", "h"),
      ("uut.ForwardA[1:0]", "b"), ("uut.ForwardB[1:0]", "b"), ("uut.EXMEM_aluout[63:0]", "h"),
      ("uut.EX_fwdA[63:0]", "h"), ("uut.EX_fwdB[63:0]", "h"), ("uut.EX_aluout[63:0]", "h")],
     "Program 3 (MUL): a result goes straight to the next instruction, no waiting"),

    ("load_use_stall", PIPE, "PipelinedWave_tb", PIPE_FILES, "load_use_stall.vcd",
     ["+start=bc", "+stop=d0", "+vcd=load_use_stall.vcd"],
     [("uut.CLK", "b"), ("uut.currentpc[63:0]", "h"), ("uut.IFID_instruction[31:0]", "h"),
      ("uut.IDEX_instruction[31:0]", "h"), ("uut.IDEX_MemRead", "b"), ("uut.stall", "b"),
      ("uut.ForwardA[1:0]", "b"), ("uut.ForwardB[1:0]", "b")],   # ForwardB: STUR's store data
     "Program 7: the CPU waits exactly 1 cycle and inserts a bubble"),

    ("branch_prediction", PIPE, "PipelinedWave_tb", PIPE_FILES, "branch_prediction.vcd",
     ["+start=70", "+stop=84", "+bhtpc=80", "+vcd=branch_prediction.vcd"],   # CBNZ at 0x80 -> bht[32]
     [("uut.CLK", "b"), ("uut.currentpc[63:0]", "h"), ("uut.IFID_instruction[31:0]", "h"),
      ("uut.IF_predtaken", "b"), ("uut.IFID_predtaken", "b"), ("uut.ID_taken", "b"),
      ("uut.ID_redirect", "b"), ("bht_watch[1:0]", "b")],
     "Program 5 (CBNZ loop): the predictor learns the loop; first iteration wrong, then right"),
]

FLAGS = {"b": "@28", "h": "@22", "d": "@24"}   # GTKWave display codes: binary, hex, decimal


def gtkw(vcd, tb, signals):
    """GTKWave save file: which .vcd to open and which signals to show, in order."""
    lines = [f'[dumpfile] "{vcd}"', "[timestart] 0", "[size] 1600 700", f"[treeopen] {tb}."]
    for name, fmt in signals:
        lines += [FLAGS[fmt], f"{tb}.{name}"]
    return "\n".join(lines) + "\n"


def make(name, folder, tb, files, vcd, args, signals, what):
    folder.mkdir(parents=True, exist_ok=True)
    sim = folder / f"{name}_sim"
    build = subprocess.run(["iverilog", "-o", str(sim)] + [src(f) for f in files],
                           capture_output=True, text=True)
    if build.returncode != 0:
        sys.exit(f"{name}: build failed\n{build.stderr}")
    # run inside the output folder, so the testbench's $dumpfile lands there
    run = subprocess.run(["vvp", "-n", str(sim)] + args, cwd=folder, capture_output=True, text=True)
    out = (run.stdout + run.stderr).strip().splitlines()
    sim.unlink(missing_ok=True)
    if not (folder / vcd).exists():
        sys.exit(f"{name}: no {vcd} was written\n" + "\n".join(out))
    save = folder / f"{name}.gtkw"
    save.write_text(gtkw(folder / vcd, tb, signals))
    print(f"{name:18s} {what}")
    if out:
        print(f"{'':18s} testbench: {out[-1]}")
    print(f"{'':18s} gtkwave {save.relative_to(ROOT)}\n")
    return save


def main():
    names = [w[0] for w in WAVES]
    pick = [a for a in sys.argv[1:] if a in names]
    bad = [a for a in sys.argv[1:] if a not in names and a != "open"]
    if bad:
        sys.exit(f"unknown waveform: {bad[0]}. Choose from: {', '.join(names)}")
    saves = [make(*w) for w in WAVES if not pick or w[0] in pick]
    if "open" in sys.argv:
        for save in saves:
            subprocess.run(["gtkwave", str(save)])


if __name__ == "__main__":
    main()
