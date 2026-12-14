# 1. Builds the SingleCycleProc --> subprocess.run(["iverilog", "-o", "trace_sim"] + VERILOG, ...) is the same as building with iverilog
# 2. Runs PROGRAM 5 from IM in Verilog
# 3. Runs PROGRAM 5 from IM in Python  with ISA
# 4. Compares (PASS/FAIL) with Summary 


import subprocess # letspython run other programs like typing in terminal. Use it to run iverilog 
import sys
import os
from legv8_iss import LEGv8, load_data, load_instructions
from paths import src   # finds each file in its folder (ALU/, Pipeline/, ...)

PROGRAMS = [
    ("Program 1 (LDUR/ORR/AND/CBZ/ADD/SUB/B/STUR)", 0x00, 0x30), # name, startPC, stopPC
    ("Program 2 (MOVZ)",                            0x34, 0x54),
    ("Program 3 (MUL)",                             0x58, 0x60),
    ("Program 4 (LSL/LSR)",                         0x64, 0x6C),
    ("Program 5 (CBNZ loop)",                       0x70, 0x84),
    ("Program 6 (pipeline, no hazards)",            0x88, 0xB8),
    ("Program 7 (load-use stalls)",                 0xBC, 0xD0),
    ("Program 8 (branch hazards)",                  0xD4, 0x104),
    # ~10,000-instruction benchmarks (bench_programs.py writes them into InstructionMemory.v)
    ("Bench A (branch-heavy loops)",                0x110, 0x148),
    ("Bench B (load-heavy array sum)",              0x200, 0x24C),
    ("Bench C (mixed dot product)",                 0x2B0, 0x31C),
    ("Bench D (load-use, linked list)",             0x380, 0x3D0),
]


VERILOG = ["SingleCycleTrace_tb.v", "SingleCycleProc.v", "SingleCycleControl.v", "ALU.v",
           "SignExtender.v", "RegisterFile.v", "NextPClogic.v", "InstructionMemory.v",
           "DataMemory.v"]

# python3 verify.py pipe  -> check the pipelined CPU instead of the single-cycle one
# python3 verify.py pipe PipelinedProc_D1.v  -> check one saved version instead
if "pipe" in sys.argv:
    cpu_file = "PipelinedProc.v"
    for arg in sys.argv[1:]:
        if arg.endswith(".v"):
            cpu_file = os.path.basename(arg)
    print("Checking", cpu_file)
    VERILOG = ["PipelinedTrace_tb.v", cpu_file, "SingleCycleControl.v", "ALU.v",
               "SignExtender.v", "RegisterFile.v", "InstructionMemory.v", "DataMemory.v"]

VERILOG = [src(f) for f in VERILOG]
build = subprocess.run(["iverilog", "-o", "trace_sim"] + VERILOG, capture_output=True, text=True)
if build.returncode != 0:
    print(build.stderr)
    sys.exit("Verilog build failed")

def verilog_log(start, stop):
    out = subprocess.run(["vvp", "-n", "trace_sim", f"+start={start:x}", f"+stop={stop:x}"],
                         capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines()
            if line.startswith("PC=") or line.startswith("TIMEOUT")]

def iss_log(start, stop):
    cpu = LEGv8(load_instructions(src("InstructionMemory.v")), load_data(src("DataMemory.v")))
    return [commit for _, _, commit in cpu.run(start, stop, max_steps=100000) if commit]

failures = 0
for name, start, stop in PROGRAMS:
    hw = verilog_log(start, stop)
    ref = iss_log(start, stop)
    if hw == ref:
        print("PASS!", name)
    else:
        failures = failures + 1
        print("FAIL!", name)

print(len(PROGRAMS) - failures, "/", len(PROGRAMS), "programs match")
