# waves.py - makes every waveform: 5 unit testbenches + 3 pipeline programs
#
#   python3 waves.py              -> all of them
#   python3 waves.py alu          -> just one (alu, control, nextpc, registerfile, signext,
#                                    forwarding, load_use_stall, branch_prediction)
#   python3 waves.py alu open     -> also open it in GTKWave
#   python3 waves.py nosim        -> only redraw the .png files from the .vcd files already there
#
# For each one it simulates the testbench and writes, into Waveforms/unit/ or Waveforms/pipeline/:
#   <name>.png   the picture used in the README (drawn by wave_plot.py, needs matplotlib)
#   <name>.vcd   the raw waveform
#   <name>.gtkw  a GTKWave layout with the same signals, to explore it yourself:
#                gtkwave Waveforms/unit/alu.gtkw

import subprocess
import sys
from paths import ROOT, src

UNIT = ROOT / "Waveforms" / "unit"
PIPE = ROOT / "Waveforms" / "pipeline"
PIPE_FILES = ["PipelinedWave_tb.v", "PipelinedProc.v", "SingleCycleControl.v", "ALU.v",
              "SignExtender.v", "RegisterFile.v", "InstructionMemory.v", "DataMemory.v"]
U = "uut."                                   # the CPU inside PipelinedWave_tb
NS = 1000                                    # pipeline / register file VCD times are in ps


def changed(name):                            # marks: shade while a signal is not 0
    return (name, lambda n: n != 0)


# Signal: (name in the testbench, label, format). Format "bit" = 1-bit line; others are buses:
#   hex, hex64 (full width), dec, reg, asm (instruction -> assembly), aluop, opcode, signop, fwd, bht
# Picture: one or more (name, windows, title, marks[, format overrides]). windows = [(t0, t1, caption)]
WAVES = [
    # ---------------- unit testbenches ----------------
    dict(name="alu", folder=UNIT, tb="ALU_tb", files=["ALU.v", "ALU_tb.v"], vcd="ALU.vcd", args=[],
         signals=[("ALUCtrl", "ALUCtrl", "aluop"), ("BusA", "BusA", "hex64"), ("BusB", "BusB", "hex64"),
                  ("BusW", "BusW (result)", "hex64"), ("expW", "expW (expected)", "hex64"), ("Zero", "Zero", "bit")],
         pictures=[
             ("alu", [(0, 80, None)], "ALU: one input pair through all 8 operations", []),
             ("alu_edge", [(8320, 8330, "max + 1 wraps to 0"), (8330, 8340, "6 × 7"),
                           (8340, 8350, "(−1) × (−1)"), (8350, 8360, "2³² × 2³²: low 64 bits = 0"),
                           (8370, 8380, "LSL by 63"), (8380, 8390, "LSR by 63 (fills 0s)")],
              "ALU: edge cases", [],
              {"BusA": "hex", "BusB": "hex", "BusW": "hex", "expW": "hex", "Zero": "flag"})],
         what="ALU: every operation, plus edge cases"),

    dict(name="control", folder=UNIT, tb="SC_Control_tb", files=["SingleCycleControl.v", "SingleCycleControl_tb.v"],
         vcd="SC_Control.vcd", args=[],
         signals=[("opcode", "opcode", "opcode"), ("Reg2Loc", "Reg2Loc", "flag"), ("ALUSrc", "ALUSrc", "flag"),
                  ("MemtoReg", "MemtoReg", "flag"), ("RegWrite", "RegWrite", "flag"), ("MemRead", "MemRead", "flag"),
                  ("MemWrite", "MemWrite", "flag"), ("Branch", "Branch", "flag"), ("Uncondbranch", "Uncondbranch", "flag"),
                  ("ALUOp", "ALUOp", "aluop"), ("SignOp", "SignOp", "signop")],
         pictures=[("control", [(0, 100, None), (110, 120, None), (130, 140, None), (210, 220, None),
                                (290, 300, None), (330, 340, None), (650, 660, None)],
                    "Control unit: each instruction and the control signals it sets", [])],
         what="Control unit: each opcode and the control signals it sets"),

    dict(name="nextpc", folder=UNIT, tb="NextPClogic_tb", files=["NextPClogic.v", "NextPClogic_tb.v"],
         vcd="NextPC.vcd", args=[],
         signals=[("CurrentPC", "CurrentPC", "hex64"), ("SignExtImm64", "SignExtImm64", "hex64"),
                  ("Uncondbranch", "Uncondbranch", "flag"), ("Branch", "Branch", "flag"),
                  ("BranchNotZero", "BranchNotZero", "flag"), ("ALUZero", "ALUZero", "flag"),
                  ("NextPC", "NextPC", "hex64"), ("expNextPC", "expNextPC", "hex64")],
         pictures=[("nextpc", [(0, 10, "no branch"), (100, 110, "B"), (400, 410, "CBZ, value ≠ 0"),
                               (600, 610, "CBZ, value = 0"), (1200, 1210, "CBNZ, value ≠ 0"),
                               (1400, 1410, "CBNZ, value = 0")],
                    "NextPC: PC + 4 or the branch target, one check from each case", [])],
         what="NextPC: PC + 4 vs. branch target for CBZ, CBNZ and B"),

    dict(name="registerfile", folder=UNIT, tb="RegisterFile_tb", files=["RegisterFile.v", "RegisterFile_tb.v"],
         vcd="RegisterFile.vcd", args=[],
         signals=[("Clk", "Clk", "bit"), ("RegWr", "RegWr", "bit"), ("RW", "RW (write reg)", "reg"),
                  ("BusW", "BusW (write data)", "hex64"), ("RA", "RA (read reg)", "reg"),
                  ("BusA", "BusA (read data)", "hex64")],
         pictures=[("registerfile", [(28 * NS, 48 * NS, "RegWr = 1: write X1, read it back"),
                                     (668 * NS, 688 * NS, "RegWr = 0: the write is ignored"),
                                     (1286 * NS, 1301 * NS, "write X31 (XZR): still reads 0")],
                    "Register file: writes on the clock edge, reads right after", [])],
         what="Register file: writes on the clock edge, reads right away, X31 always reads 0"),

    dict(name="signext", folder=UNIT, tb="SignExtender_tb", files=["SignExtender.v", "SignExtender_tb.v"],
         vcd="signext.vcd", args=[],
         signals=[("sign", "SignOp", "signop"), ("instruction", "Instruction[25:0]", "hex"),
                  ("out", "SignExOut", "hex64"), ("expected", "expected", "hex64")],
         pictures=[("signext", [(0, 10, "I-type"), (1000, 1010, "D-type"), (2020, 2030, "CB-type"),
                                (3010, 3020, "B-type"), (4070, 4080, "MOVZ"), (5000, 5010, "shamt")],
                    "Sign extender: one check from each immediate type", [])],
         what="Sign extender: I, D, CB, B, MOVZ and shift-amount immediates"),

    # ---------------- pipeline (final CPU, D3) ----------------
    dict(name="forwarding", folder=PIPE, tb="PipelinedWave_tb", files=PIPE_FILES, vcd="forwarding.vcd",
         args=["+start=58", "+stop=60", "+vcd=forwarding.vcd"], clock=U + "CLK",
         signals=[(U + "IFID_instruction", "IF/ID (decode)", "asm"), (U + "IDEX_instruction", "ID/EX (execute)", "asm"),
                  (U + "ForwardA", "ForwardA source", "fwd"), (U + "ForwardB", "ForwardB source", "fwd"),
                  (U + "EXMEM_aluout", "EXMEM_aluout", "hex"), (U + "EX_fwdA", "EX_fwdA (ALU A)", "hex"),
                  (U + "EX_fwdB", "EX_fwdB (ALU B)", "hex"), (U + "EX_aluout", "EX_aluout", "hex")],
         pictures=[("forwarding", [(120 * NS, 780 * NS, None)],
                    "Forwarding: MUL X11, X9, X10 gets both inputs without waiting",
                    [(U + "ForwardB", lambda n: n != 0, "MUL in EX: both inputs forwarded", "#1a7f37")])],
         what="Program 3 (MUL): a result goes straight to the next instruction, no waiting"),

    dict(name="load_use_stall", folder=PIPE, tb="PipelinedWave_tb", files=PIPE_FILES, vcd="load_use_stall.vcd",
         args=["+start=bc", "+stop=d0", "+vcd=load_use_stall.vcd"], clock=U + "CLK",
         signals=[(U + "currentpc", "PC (fetch)", "hex"), (U + "IFID_instruction", "IF/ID (decode)", "asm"),
                  (U + "IDEX_instruction", "ID/EX (execute)", "asm"), (U + "IDEX_MemRead", "IDEX_MemRead", "bit"),
                  (U + "stall", "stall", "bit"), (U + "ForwardA", "ForwardA source", "fwd"), (U + "ForwardB", "ForwardB source", "fwd")],
         pictures=[("load_use_stall", [(60 * NS, 1500 * NS, None)],
                    "Load-use stall: each load used right away costs exactly 1 cycle",
                    [(U + "stall", lambda n: n != 0, "stall: bubble", "#cf222e")])],
         what="Program 7: the CPU waits exactly 1 cycle and inserts a bubble"),

    dict(name="branch_prediction", folder=PIPE, tb="PipelinedWave_tb", files=PIPE_FILES, vcd="branch_prediction.vcd",
         args=["+start=70", "+stop=84", "+bhtpc=80", "+vcd=branch_prediction.vcd"], clock=U + "CLK",
         signals=[(U + "currentpc", "PC (fetch)", "hex"), (U + "IFID_instruction", "IF/ID (decode)", "asm"),
                  (U + "IF_predtaken", "IF_predtaken", "bit"), (U + "IFID_predtaken", "IFID_predtaken", "bit"),
                  (U + "ID_taken", "ID_taken", "bit"), (U + "ID_redirect", "ID_redirect", "bit"),
                  ("bht_watch", "bht[CBNZ]", "bht")],
         pictures=[("branch_prediction", [(60 * NS, 3060 * NS, None)],
                    "Branch prediction: the 2-bit predictor learns the CBNZ loop",
                    [(U + "ID_redirect", lambda n: n != 0, "wrong guess: flush 1", "#cf222e"),
                     (U + "stall", lambda n: n != 0, "waits for X9", "#9a6700")])],
         what="Program 5 (CBNZ loop): the predictor learns the loop; first iteration wrong, then right"),
]

FLAGS = {"bit": "@28", "bin": "@28", "aluop": "@28", "signop": "@28", "fwd": "@28", "bht": "@28",
         "dec": "@24", "reg": "@24"}           # GTKWave display codes: 28 binary, 24 decimal, 22 hex


def gtkw(vcd, tb, signals, widths):
    lines = [f'[dumpfile] "{vcd}"', "[timestart] 0", "[size] 1600 700", f"[treeopen] {tb}."]
    for name, _, fmt in signals:
        full = f"{tb}.{name}"
        lines += [FLAGS.get(fmt, "@22"), full + (f"[{widths[full] - 1}:0]" if widths.get(full, 1) > 1 else "")]
    return "\n".join(lines) + "\n"


def simulate(cfg):
    """Build and run the testbench. Returns its printed lines."""
    folder, name = cfg["folder"], cfg["name"]
    sim = folder / f"{name}_sim"
    build = subprocess.run(["iverilog", "-o", str(sim)] + [src(f) for f in cfg["files"]],
                           capture_output=True, text=True)
    if build.returncode != 0:
        sys.exit(f"{name}: build failed\n{build.stderr}")
    # run inside the output folder, so the testbench's $dumpfile lands there
    run = subprocess.run(["vvp", "-n", str(sim)] + cfg["args"], cwd=folder, capture_output=True, text=True)
    sim.unlink(missing_ok=True)
    out = (run.stdout + run.stderr).strip().splitlines()
    if not (folder / cfg["vcd"]).exists():
        sys.exit(f"{name}: no {cfg['vcd']} was written\n" + "\n".join(out))
    return out


def make(cfg):
    folder, name, tb = cfg["folder"], cfg["name"], cfg["tb"]
    folder.mkdir(parents=True, exist_ok=True)
    vcd = folder / cfg["vcd"]
    # nosim: just redraw the pictures from the .vcd that's already there
    out = [] if ("nosim" in sys.argv and vcd.exists()) else simulate(cfg)

    from vcd import read_vcd
    trace = read_vcd(vcd)
    widths = {k: max((len(v) for _, v in tr), default=1) for k, tr in trace.items()}
    save = folder / f"{name}.gtkw"
    save.write_text(gtkw(vcd, tb, cfg["signals"], widths))

    print(f"{name:18s} {cfg['what']}")
    result = [l for l in out if "pass" in l.lower() or "error" in l.lower() or "fail" in l.lower()]
    if result:
        print(f"{'':18s} testbench: {result[-1].strip()}")

    try:
        from wave_plot import render
    except ImportError:
        print(f"{'':18s} (matplotlib not installed: no .png)")
        return save
    clock = f"{tb}.{cfg['clock']}" if cfg.get("clock") else None
    for png, windows, title, marks, *override in cfg["pictures"]:
        formats = override[0] if override else {}       # per-picture format changes
        full = [(f"{tb}.{n}", label, formats.get(n, fmt)) for n, label, fmt in cfg["signals"]]
        render(vcd, folder / f"{png}.png", full, windows, title, clock=clock,
               marks=[(f"{tb}.{n}", test, text, color) for n, test, text, color in marks])
        print(f"{'':18s} wrote {(folder / (png + '.png')).relative_to(ROOT)}")
    return save


def main():
    names = [w["name"] for w in WAVES]
    pick = [a for a in sys.argv[1:] if a in names]
    bad = [a for a in sys.argv[1:] if a not in names and a not in ("open", "nosim")]
    if bad:
        sys.exit(f"unknown waveform: {bad[0]}. Choose from: {', '.join(names)}")
    saves = [make(w) for w in WAVES if not pick or w["name"] in pick]
    if "open" in sys.argv:
        for save in saves:
            subprocess.run(["gtkwave", str(save)])


if __name__ == "__main__":
    main()
