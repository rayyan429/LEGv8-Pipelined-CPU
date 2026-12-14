# LEGv8 5-Stage Pipelined CPU (Verilog)

A single-cycle LEGv8 CPU extended into a 5-stage pipeline with forwarding, hazard detection and a 2-bit branch predictor, verified against a Python golden model. **1.78x faster** than the no-forwarding baseline (2.97x the single-cycle throughput).

---

## Results

All 3 benchmarks combined (~30,000 instructions). Cycle counts come from simulation. Every version passes all 11 programs against the golden model first. Full tables: [`results.md`](results.md).

<img src="results_cpi.png" alt="CPI per benchmark for each design version" width="800">

### Overall throughput

| Version | Cycles | CPI | IPC | Speedup vs. before | Speedup vs. single-cycle* |
|---|---|---|---|---|---|
| Single-cycle | 30,226 | 1.000 | 1.000 | n/a | 1.00x |
| Before (no forwarding) | 72,441 | 2.397 | 0.417 | 1.00x | 1.67x |
| D1 (+ forwarding) | 51,069 | 1.690 | 0.592 | 1.42x | 2.37x |
| **D3** (+ branch in ID, predictor) | **40,651** | **1.345** | **0.744** | **1.78x** | **2.97x** |

### Latency vs. throughput*

Pipelining makes each instruction take *longer* from start to finish, but finishes far more instructions per second.

| Design | Clock period | Latency of one instruction | Measured throughput |
|---|---|---|---|
| Single-cycle | 800 ps | 800 ps | 1,250 MIPS |
| D3 pipeline | 200 ps | 1,000 ps (5 stages) | **3,718 MIPS** (2.97x) |

<sub>*Clock periods use textbook stage delays (Patterson & Hennessy: fetch 200 ps, register read 100 ps, ALU 200 ps, memory 200 ps, write-back 100 ps). Real timing will come from the FPGA build.</sub>

### Where the cycles go (CPI breakdown)

<img src="results_breakdown.png" alt="CPI breakdown: base, data-hazard stalls, branch penalty" width="600">

| Version | Base | + Data-hazard stalls | + Branch penalty | = CPI |
|---|---|---|---|---|
| Before | 1.000 | 0.807 | 0.590 | 2.397 |
| D1 | 1.000 | **0.100** | 0.590 | 1.690 |
| D3 | 1.000 | 0.100 | **0.245** | 1.345 |

Forwarding removes 88% of data-hazard stall cycles. Moving branches to ID and adding the predictor removes 58% of the branch penalty.

### Branch penalty

| Version | Prediction accuracy | Cycles lost to branches | Penalty per branch | Branch speedup |
|---|---|---|---|---|
| Before / D1 (always "not taken") | 9.8% | 17,823 | 2.71 cycles | 1.00x |
| **D3** (2-bit predictor) | **87.5%** | **7,405** | **1.12 cycles** (−58%) | **2.41x** |

### Load-use hazards (Bench B: load-heavy array sum, 1,920 load-use pairs)

| Version | Cycles | CPI | Data-hazard stall cycles | Stalls per load-use pair | Speedup vs. before |
|---|---|---|---|---|---|
| Before | 23,786 | 2.377 | 7,926 | 4.13 | 1.00x |
| D1 | 17,780 | 1.777 | 1,920 | **1.00** (the minimum) | 1.34x |
| D3 | 14,007 | 1.400 | 1,920 | 1.00 | 1.70x |

Forwarding cuts data-hazard stall cycles on this benchmark by 76%, down to exactly 1 cycle per load-use pair: the one case forwarding can't fix. ("Before" averages above 2 because without forwarding it also stalls on every ALU result used right away, like SUBI → CBNZ.)

---

## Features

- **5 stages:** IF / ID / EX / MEM / WB, with IF/ID, ID/EX, EX/MEM and MEM/WB pipeline registers
- **Forwarding unit:** EX/MEM and MEM/WB → EX, plus EX/MEM → ID for branches
- **Load-use hazard detection:** stalls 1 cycle and inserts a bubble
- **Branches decided in ID:** a wrong guess flushes only 1 instruction
- **2-bit branch predictor:** 64-entry branch history table, with the branch target calculated in IF
- **Added instructions:** `MUL`, `LSL`, `LSR`, `CBNZ` (on top of `LDUR`, `STUR`, `ADD`, `SUB`, `AND`, `ORR`, `ADDI`, `SUBI`, `MOVZ`, `B`, `CBZ`)

### New instructions (single-cycle CPU)
- **MUL:** ALU op `0100` and a new control row
- **LSL / LSR:** ALU ops `0110` / `0111`, plus a new `SHAMTtype` in the sign extender for the 6-bit shift amount
- **CBNZ:** a `BranchNotZero` signal (instruction bit 24) and an XOR in `NextPClogic.v` that flips the zero test
- **Control unit:** new opcode rows, renumbered ALU codes, and `MOVZ`/`CBZ` moved to PassB (`0101`)

### Pipeline
- Control signals travel with each instruction and are dropped once their stage has used them
- The register file is written from WB, with a write-through bypass in ID
- Reset fills the pipeline with bubbles (NOP = `ADD XZR, XZR, XZR`)
- Each instruction's PC and instruction word travel down the pipeline for logging

### Hazard handling
- **Forwarding:** EX/MEM → EX and MEM/WB → EX, for both ALU inputs and the store data
- **Load-use stall:** freezes the PC and IF/ID and inserts a bubble into ID/EX
- **Precise hazard check:** only compares registers an instruction actually reads (`ID_readsA` / `ID_readsB`). This fixed a deadlock caused by don't-care `x` fields.

### Branch handling
- **D1:** branch decided in MEM, 3 wrong-path instructions flushed
- **D3:** target adder and zero test moved up to ID, so only 1 instruction is flushed
- EX/MEM → ID forwarding for `CBZ`/`CBNZ`, plus a branch-operand stall when the value isn't ready yet
- 2-bit predictor: predicts in IF, corrected in ID. The branch type and target are worked out in IF, so a correctly guessed branch costs 0 cycles.

---

## Pipeline Diagram

<img src="Diagrams/pipeline.png" alt="5-stage pipeline: IF, ID, EX, MEM, WB with pipeline registers" width="900">

The base 5-stage layout with its four pipeline registers. On top of this, the final design (D3) adds the forwarding unit, the load-use hazard unit, branch resolution in ID, and the branch predictor in IF.

<sub>Figure: "Internal Architecture of the Pipelined MIPS (5 Stages)", [ResearchGate](https://www.researchgate.net/figure/nternal-Architecture-of-the-Pipelined-MIPS-5-Stages_fig60_278636144).</sub>

## Single-Cycle Datapath and Control

<img src="Diagrams/control.png" alt="Single-cycle LEGv8 datapath with control unit" width="800">

The single-cycle CPU the pipeline is built from. The blue lines are the control signals from [`SingleCycleControl.v`](Control_SingleCycle/SingleCycleControl.v). In this design `SignOp` is 3 bits wide (not 2) to fit the MOVZ and shift-amount types, and `ALUOp` is 4 bits.

<sub>Figure: ECEN 350, Texas A&M (based on Patterson & Hennessy, *Computer Organization and Design: ARM Edition*).</sub>

---

## Verification

- **Golden model:** [`legv8_iss.py`](Python_Verification/legv8_iss.py) is an instruction-set simulator written straight from the ISA, not from the Verilog.
- **Line-by-line check:** [`verify.py`](Python_Verification/verify.py) runs each program on the Verilog CPU and on the simulator, then compares every register and memory write. **11/11 programs** match on every version.
- **Trace testbenches:** [`SingleCycleTrace_tb.v`](Control_SingleCycle/SingleCycleTrace_tb.v) and [`PipelinedTrace_tb.v`](Pipeline/PipelinedTrace_tb.v) print every register and memory write in program order, in the same format as the simulator. The pipelined one also counts stalls, branch stalls, branches, wrong guesses and flushes.
- **Unit testbenches**, updated for the new instructions:
  - `ALU_tb.v`: checks for MUL, LSL and LSR
  - `SignExtender_tb.v`: 3-bit SignOp, MOVZ and shift-amount loops, and an error counter (it used to print "pass" no matter what)
  - `SingleCycleControl_tb.v`: widened to 15 bits, with MOVZ/CBNZ/MUL/LSL/LSR checks (75 tests)
  - `NextPClogic_tb.v`: all 16 input combinations, including `BranchNotZero`
- **Mutation tests:** bugs planted on purpose to prove each testbench catches them.

### Test programs

| Program | Address | What it tests |
|---|---|---|
| 1 | `0x00–0x30` | LDUR, ORR, AND, CBZ, ADD, SUB, B, STUR |
| 2 | `0x34–0x54` | MOVZ |
| 3 | `0x58–0x60` | MUL |
| 4 | `0x64–0x6C` | LSL / LSR |
| 5 | `0x70–0x84` | CBNZ loop |
| 6 | `0x88–0xB8` | Pipeline with no hazards (NOP-separated) |
| 7 | `0xBC–0xD0` | Load-use stalls |
| 8 | `0xD4–0x104` | Branch hazards: load → CBZ, ALU → CBNZ, forwarding into ID |
| Bench A | `0x110–0x148` | Branch-heavy nested loops (~10k instructions, 34% branches) |
| Bench B | `0x200–0x24C` | Load-heavy array sum (~10k instructions) |
| Bench C | `0x2B0–0x31C` | Mixed dot product with MUL / LSR / ORR (~10k instructions) |

Benchmarks are written in assembly in [`bench.py`](Python_Verification/bench.py), which has a small built-in assembler.

---

## Waveforms

### 1. Forwarding: Program 3 (MUL), `0x58–0x60`
A result goes straight to the next instruction without waiting. When the MUL reaches EX, `ForwardB = 10` takes X10 from EX/MEM (1 instruction ahead) and `ForwardA = 01` takes X9 from MEM/WB (2 ahead), so `EX_aluout` = 6 × 7 = `0x2A` with no stall.

<img src="Waveforms/pipeline/forwarding.png" alt="Forwarding waveform">

**What you're seeing:** `MOVZ X9, #6` and `MOVZ X10, #7` go through the pipeline back to back, with `MUL X11, X9, X10` (`9B0A7D2B`) right behind them. At ~550 ns the MUL is in EX, but neither value has been written to the register file yet. The forwarding unit sets `ForwardB = 10` to take X10 = 7 from EX/MEM, and `ForwardA = 01` to take X9 = 6 from MEM/WB. `EX_fwdA`/`EX_fwdB` show 6 and 7, and `EX_aluout` gives `0x2A` (42) that same cycle. A new instruction enters every cycle, so there's no stall. (The red `x` values belong to MOVZ/LSL, which don't read those registers, so the ALU ignores them.)

### 2. Load-use stall: Program 7, `0xBC–0xD0`
The CPU waits exactly 1 cycle and inserts a bubble. Each time a load (`IDEX_MemRead = 1`) is followed by an instruction that needs its value, `stall` goes high for one cycle: `currentpc` and `IFID_instruction` hold still, and `IDEX_instruction` becomes a NOP (`8B1F03FF`). The waiting instruction then gets the loaded value forwarded from MEM/WB (`ForwardA = 01`).

<img src="Waveforms/pipeline/load_use_stall.png" alt="Load-use stall waveform">

**What you're seeing:** three loads, each used by the very next instruction:
1. **~300 ns:** `LDUR X1` (`F84003E1`) is in EX and `ADD X2, X1, X1` (`8B010022`) is waiting in ID. `stall` goes high for one cycle and `currentpc` holds at `0xC4`. A NOP (`8B1F03FF`) goes into EX in place of the ADD. Next cycle the ADD moves on and gets X1 through `ForwardA = 01`.
2. **~660 ns:** the same thing for `LDUR X3` → `STUR X3` (`F80383E3`): one stall, one bubble.
3. **~1020 ns:** the same for `LDUR X4` → `SUB X5, X4, X2` (`CB020085`), and the SUB gets X4 through `ForwardA = 01`.

Each stall lasts exactly 1 cycle, the minimum, because a loaded value only exists after MEM.

### 3. Branch prediction: Program 5 (CBNZ loop), `0x70–0x84`, on D3
The predictor learns the loop. Watch `ID_redirect` fire on the first iteration (wrong guess), then stay low once the `bht` counter for the CBNZ moves to "taken" and `IF_predtaken` matches `ID_taken`.

<!-- <img src="Waveforms/pipeline/branch_prediction.png" alt="Branch prediction waveform"> -->
> _Waveform coming soon_

### Unit testbenches

| Unit | What it shows |
|---|---|
| ALU | Every operation (AND, ORR, ADD, SUB, MUL, PassB, LSL, LSR); `BusW` matches the expected `expW` |
| Control | Each opcode and the control signals it sets |
| NextPC | PC + 4 vs. branch target for CBZ, CBNZ and B |
| Register file | Writes on the clock edge, reads right away, X31 always reads 0 |
| Sign extender | I, D, CB, B, MOVZ and shift-amount immediates |

<!-- <img src="Waveforms/unit/alu.png" alt="ALU waveform"> -->
<!-- <img src="Waveforms/unit/control.png" alt="Control waveform"> -->
<!-- <img src="Waveforms/unit/nextpc.png" alt="NextPC waveform"> -->
<!-- <img src="Waveforms/unit/registerfile.png" alt="Register file waveform"> -->
<!-- <img src="Waveforms/unit/signext.png" alt="Sign extender waveform"> -->
> _Waveforms coming soon_

To make any of these yourself, see [How to Run, step 5](#5-make-the-waveforms).

---

## Design Versions

All three are in [`Pipeline/`](Pipeline/). `PipelinedProc.v` is the final design (same as D3).

| Version | File | Adds | CPI |
|---|---|---|---|
| Before | `PipelinedProc_before.v` | 5-stage pipeline; dependencies wait until write-back; branches decided in MEM (3-cycle penalty) | 2.40 |
| D1 | `PipelinedProc_D1.v` | Forwarding (EX/MEM, MEM/WB → EX); load-use stall only when forwarding can't help | 1.69 |
| D3 | `PipelinedProc_D3.v` | Branches decided in ID (1-cycle penalty); 2-bit predictor + branch target in IF | 1.35 |

---

## How to Run

Tested on a Raspberry Pi 500 (Raspberry Pi OS) with Icarus Verilog 12 and Python 3. Any Linux or macOS machine works the same way.

### 1. Install and clone

```bash
sudo apt install iverilog python3 python3-matplotlib   # macOS: brew install icarus-verilog
git clone https://github.com/rayyan429/LEGv8-Pipelined-CPU.git
cd LEGv8-Pipelined-CPU/Python_Verification
```

`matplotlib` is only needed for the charts. Without it, `bench.py` still writes `results.md`.

### 2. Check every CPU against the golden model

```bash
python3 verify.py                                # single-cycle CPU
python3 verify.py pipe PipelinedProc_before.v    # pipeline, no forwarding
python3 verify.py pipe PipelinedProc_D1.v        # + forwarding
python3 verify.py pipe PipelinedProc_D3.v        # final design (same as PipelinedProc.v)
```

Each one runs all 11 programs on the Verilog CPU and on the Python simulator, then compares every register and memory write. Expected output:

```
Checking PipelinedProc_D3.v
PASS! Program 1 (LDUR/ORR/AND/CBZ/ADD/SUB/B/STUR)
PASS! Program 2 (MOVZ)
...
PASS! Bench C (mixed dot product)
11 / 11 programs match
```

A `FAIL!` line means the hardware and the golden model disagreed somewhere in that program.

### 3. Run the benchmarks

```bash
python3 bench.py
```

This runs Bench A–C on all three pipeline versions and prints the cycles, CPI, stalls, branch penalty and prediction accuracy for each. Expected output (first benchmark):

```
Bench A (branch-heavy loops): 10036 instructions, 3400 branches, 0 loads, 0 load-use pairs
  Before  no forwarding        cycles= 26187  CPI=2.609  data stalls= 7480  branch cycles lost= 8667  accuracy=15.0%
  D1  forwarding, branch@MEM   cycles= 18707  CPI=1.864  data stalls=    0  branch cycles lost= 8667  accuracy=15.0%
  D3  branch@ID + predictor    cycles= 14123  CPI=1.407  data stalls=    0  branch cycles lost= 4083  accuracy=79.9%
...
Wrote results_cpi.png, results_breakdown.png
Wrote results.md
```

The results files go in the repo's top folder. The simulations are deterministic, so you should get exactly the numbers in [`results.md`](results.md).

### 4. Unit testbenches

Run from the repo's top folder. Each one prints its pass/fail results and writes a `.vcd` waveform you can open in [GTKWave](https://gtkwave.sourceforge.net/) (`gtkwave ALU.vcd`).

```bash
cd LEGv8-Pipelined-CPU

# ALU
iverilog -o alu_tb ALU/ALU.v ALU/ALU_tb.v && vvp alu_tb

# Control unit
iverilog -o control_tb Control_SingleCycle/SingleCycleControl.v Control_SingleCycle/SingleCycleControl_tb.v && vvp control_tb

# NextPC logic
iverilog -o nextpc_tb NextPC/NextPClogic.v NextPC/NextPClogic_tb.v && vvp nextpc_tb

# Register file
iverilog -o regfile_tb RegisterFile/RegisterFile.v RegisterFile/RegisterFile_tb.v && vvp regfile_tb

# Sign extender
iverilog -o signext_tb SignExtender/SignExtender.v SignExtender/SignExtender_tb.v && vvp signext_tb

# Whole single-cycle CPU on the test programs
iverilog -o singlecycle_tb Control_SingleCycle/SingleCycleProcTest.v Control_SingleCycle/SingleCycleProc.v \
  Control_SingleCycle/SingleCycleControl.v ALU/ALU.v SignExtender/SignExtender.v RegisterFile/RegisterFile.v \
  NextPC/NextPClogic.v Memory/InstructionMemory.v Memory/DataMemory.v && vvp singlecycle_tb
```

### 5. Make the waveforms

```bash
sudo apt install gtkwave
cd Python_Verification
python3 waves.py                    # all 8 waveforms
python3 waves.py alu open           # just one, then open it in GTKWave
```

Names: `alu`, `control`, `nextpc`, `registerfile`, `signext` (unit testbenches) and `forwarding`, `load_use_stall`, `branch_prediction` (pipeline, final CPU). Each one writes a `.vcd` and a `.gtkw` layout into `Waveforms/unit/` or `Waveforms/pipeline/`. The layout opens with the right signals already added:

```bash
gtkwave ../Waveforms/pipeline/forwarding.gtkw
```

### 6. Run one program on its own

```bash
cd Python_Verification
python3 legv8_iss.py --start 0x70 --stop 0x84 --verbose   # golden model, Program 5 (CBNZ loop)
```

`--verbose` prints every instruction with its disassembly next to the register or memory write it makes.

---

## Project Structure

```
├── ALU/
│   ├── ALU.v                      # 64-bit ALU: AND, ORR, ADD, SUB, MUL, PassB, LSL, LSR
│   └── ALU_tb.v                   # ALU unit testbench
├── Control_SingleCycle/
│   ├── SingleCycleControl.v       # Main control unit: opcode -> control signals
│   ├── SingleCycleControl_tb.v    # Control unit testbench
│   ├── SingleCycleProc.v          # Original single-cycle CPU
│   ├── SingleCycleProcTest.v      # Single-cycle CPU test programs
│   └── SingleCycleTrace_tb.v      # Prints a commit log for verify.py
├── Memory/
│   ├── InstructionMemory.v        # Test programs + benchmarks
│   └── DataMemory.v               # 1 KB big-endian data memory
├── NextPC/
│   ├── NextPClogic.v              # PC + 4 / branch target select (CBZ, CBNZ, B)
│   └── NextPClogic_tb.v           # NextPC testbench
├── Pipeline/
│   ├── PipelinedProc.v            # Final 5-stage pipelined CPU (D3)
│   ├── PipelinedProc_before.v     # Version: no forwarding
│   ├── PipelinedProc_D1.v         # Version: forwarding + load-use stall
│   ├── PipelinedProc_D3.v         # Version: branch in ID + 2-bit predictor
│   ├── PipelinedTrace_tb.v        # Commit log + performance counters
│   └── PipelinedWave_tb.v         # Waveform dump for one program (used by waves.py)
├── RegisterFile/
│   ├── RegisterFile.v             # 32 x 64-bit registers, XZR hard-wired to 0
│   └── RegisterFile_tb.v          # Register file testbench
├── SignExtender/
│   ├── SignExtender.v             # Immediates for I, D, CB, B, MOVZ, shamt
│   └── SignExtender_tb.v          # Sign extender testbench
├── Python_Verification/
│   ├── legv8_iss.py               # Golden-model instruction-set simulator
│   ├── verify.py                  # Verilog vs. golden model, line by line
│   ├── bench.py                   # Assembler, benchmark programs, CPI measurement
│   ├── waves.py                   # Makes all 8 waveforms + GTKWave layouts
│   └── paths.py                   # Finds source files across the folders
├── results.md                     # Full benchmark results (generated by bench.py)
├── results_cpi.png                # CPI per benchmark chart
├── results_breakdown.png          # CPI breakdown chart
├── Waveforms/                     # Pipeline and unit waveform screenshots
└── Diagrams/                      # Pipeline and control diagrams
```

Each module folder also has its `.vcd` waveform dump from the unit testbench.

---

## Next Steps

- FPGA implementation on the **ZYBO Z7-10** (in progress)

---

*Single-cycle base built in ECEN 350 at Texas A&M, extended independently.*
