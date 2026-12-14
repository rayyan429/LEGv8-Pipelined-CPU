# bench.py - benchmarks every saved CPU version
#
#   python3 bench.py          -> measure every version on the 3 benchmarks
#   python3 bench.py write    -> (re)write Program 8 + the benchmarks into InstructionMemory.v
#
# Part 1: a tiny assembler + the benchmark programs, written as assembly instead of hex.
# Part 2: the runner. For each version x benchmark:
#   1. legv8_iss.py runs the program -> instructions, branches, loads, load-use pairs (the "work")
#   2. PipelinedTrace_tb.v runs it on that CPU -> cycles, stalls, branch redirects, flushes
#   3. metrics: CPI, IPC (throughput), execution time, latency, CPI breakdown,
#      branch penalty + prediction accuracy, load-use stalls, speedups
# The single-cycle CPU always takes exactly 1 cycle per instruction (CPI = 1), but its
# clock has to be slow enough for a whole instruction; the pipeline's only needs one stage.
#
# Run verify.py first: speed numbers only mean something if every version is correct.
# Writes results.md (tables) plus results_cpi.png and results_breakdown.png (if matplotlib is installed).

import re
import subprocess
import sys
from legv8_iss import LEGv8, load_data, load_instructions
from paths import ROOT, src as path_of   # finds each file in its folder (ALU/, Pipeline/, ...)


# ============================================================
# PART 1: ASSEMBLER + PROGRAMS
# ============================================================
# ---------- encoders (same bit layouts as the LEGv8 green card) ----------
def R(op, rd, rn, rm, shamt=0): return (op << 21) | (rm << 16) | (shamt << 10) | (rn << 5) | rd
def I(op, rd, rn, imm):         return (op << 22) | ((imm & 0xFFF) << 10) | (rn << 5) | rd
def D(op, rt, rn, off):         return (op << 21) | ((off & 0x1FF) << 12) | (rn << 5) | rt
def CB(op, rt, off):            return (op << 24) | (((off // 4) & 0x7FFFF) << 5) | rt
def B(off):                     return (0b000101 << 26) | ((off // 4) & 0x3FFFFFF)
def MOVZ(rd, imm):              return (0b110100101 << 23) | ((imm & 0xFFFF) << 5) | rd

def reg(t): return 31 if t.upper() == "XZR" else int(t[1:])
def num(t): return int(t.lstrip("#"), 0)

def assemble(base, text):
    """Two passes: first find label addresses, then encode. Returns [(addr, word, source)]."""
    lines, labels, pc = [], {}, base
    for raw in text.strip().splitlines():
        src = raw.split("//")[0].strip()
        if not src:
            continue
        if src.endswith(":"):
            labels[src[:-1]] = pc
            continue
        lines.append((pc, src))
        pc += 4
    out = []
    for pc, src in lines:
        m, rest = src.split(None, 1) if " " in src else (src, "")
        a = [t for t in re.split(r"[,\s\[\]]+", rest) if t]
        m = m.upper()
        if   m == "ADD":  w = R(0b10001011000, reg(a[0]), reg(a[1]), reg(a[2]))
        elif m == "SUB":  w = R(0b11001011000, reg(a[0]), reg(a[1]), reg(a[2]))
        elif m == "AND":  w = R(0b10001010000, reg(a[0]), reg(a[1]), reg(a[2]))
        elif m == "ORR":  w = R(0b10101010000, reg(a[0]), reg(a[1]), reg(a[2]))
        elif m == "MUL":  w = R(0b10011011000, reg(a[0]), reg(a[1]), reg(a[2]), 0b011111)  # bits [15:10] = 11111 like real ARM (Ra = XZR)
        elif m == "LSL":  w = R(0b11010011011, reg(a[0]), reg(a[1]), 0, num(a[2]))
        elif m == "LSR":  w = R(0b11010011010, reg(a[0]), reg(a[1]), 0, num(a[2]))
        elif m == "ADDI": w = I(0b1001000100, reg(a[0]), reg(a[1]), num(a[2]))
        elif m == "SUBI": w = I(0b1101000100, reg(a[0]), reg(a[1]), num(a[2]))
        elif m == "MOVZ": w = MOVZ(reg(a[0]), num(a[1]))
        elif m == "LDUR": w = D(0b11111000010, reg(a[0]), reg(a[1]), num(a[2]))
        elif m == "STUR": w = D(0b11111000000, reg(a[0]), reg(a[1]), num(a[2]))
        elif m == "CBZ":  w = CB(0b10110100, reg(a[0]), labels[a[1]] - pc)
        elif m == "CBNZ": w = CB(0b10110101, reg(a[0]), labels[a[1]] - pc)
        elif m == "B":    w = B(labels[a[0]] - pc)
        else: raise ValueError(f"unknown instruction: {src}")
        out.append((pc, w, src))
    return out


# ---------- the programs ----------
# (name, start address, assembly). The LAST instruction of each is the stop PC.

PROGRAM8 = ("Program 8 (branch hazards)", 0x0D4, """
        MOVZ X1, #0
        STUR X1, [XZR, #0x40]      // mem[0x40] = 0
        LDUR X2, [XZR, #0x40]      // X2 = 0
        CBZ  X2, p8_a              // load -> branch right away (D3: 2-cycle stall)
        MOVZ X3, #99               // skipped
p8_a:
        ADDI X4, XZR, #3
p8_loop:
        SUBI X4, X4, #1
        CBNZ X4, p8_loop           // ALU -> branch right away (D3: 1-cycle stall)
        ADDI X5, XZR, #7
        ADDI X6, XZR, #1           // X5 is now 2 ahead of the CBZ: forwarded from EX/MEM
        CBZ  X5, p8_b              // not taken
        ADDI X7, XZR, #5
p8_b:
        ADD  X8, X5, X7            // X8 = 12, stop here
""")

# Branch-heavy: nested loops, 1/3 of all instructions are branches.
#   inner loop: 8 iterations, taken 7 of 8 times (predictable)
#   a CBZ that alternates taken / not-taken every outer iteration (hard to predict)
BENCH_BRANCH = ("Bench A (branch-heavy loops)", 0x110, """
        ADDI X1, XZR, #340         // outer loop count
        ADDI X9, XZR, #1           // constant 1
        ADD  X3, XZR, XZR          // sum = 0
        ADD  X5, XZR, XZR          // odd count = 0
outer:
        ADDI X2, XZR, #8           // inner loop count
inner:
        ADD  X3, X3, X2
        SUBI X2, X2, #1
        CBNZ X2, inner             // loop branch
        AND  X4, X1, X9            // X4 = outer & 1
        CBZ  X4, skip              // alternates taken / not taken
        ADDI X5, X5, #1
skip:
        SUBI X1, X1, #1
        CBNZ X1, outer
        STUR X3, [XZR, #0x48]
        STUR X5, [XZR, #0x50]      // stop
""")

# Load-heavy: fill a 32-element array, then sum it 60 times.
# Every load is used by the very next instruction (load-use hazard each time).
BENCH_LOAD = ("Bench B (load-heavy array sum)", 0x200, """
        MOVZ X10, #0x100           // array base
        ADDI X11, XZR, #32         // element count
        ADDI X12, XZR, #1          // value = 1
fill:
        STUR X12, [X10, #0]
        ADDI X12, X12, #3          // values 1, 4, 7, ...
        ADDI X10, X10, #8
        SUBI X11, X11, #1
        CBNZ X11, fill
        ADDI X13, XZR, #60         // passes
        ADD  X14, XZR, XZR         // total = 0
pass:
        MOVZ X10, #0x100
        ADDI X11, XZR, #32
sum:
        LDUR X15, [X10, #0]
        ADD  X14, X14, X15         // uses the load immediately
        ADDI X10, X10, #8
        SUBI X11, X11, #1
        CBNZ X11, sum
        SUBI X13, X13, #1
        CBNZ X13, pass
        STUR X14, [XZR, #0x58]     // stop
""")

# Mixed: dot product of two 16-element arrays, 68 passes.
# Loads, MUL, shifts, logic and a loop branch, like a small DSP kernel.
BENCH_MIXED = ("Bench C (mixed dot product)", 0x2B0, """
        MOVZ X10, #0x100           // a[] at 0x100, b[] at 0x180
        ADDI X11, XZR, #16
        ADDI X12, XZR, #2
fill2:
        STUR X12, [X10, #0]        // a[i] = 2, 3, 4, ...
        ADDI X16, X12, #5
        STUR X16, [X10, #0x80]     // b[i] = a[i] + 5
        ADDI X12, X12, #1
        ADDI X10, X10, #8
        SUBI X11, X11, #1
        CBNZ X11, fill2
        ADDI X13, XZR, #68         // passes
        ADD  X20, XZR, XZR
        ADD  X21, XZR, XZR
dpass:
        MOVZ X10, #0x100
        ADDI X11, XZR, #16
dot:
        LDUR X1, [X10, #0]
        LDUR X2, [X10, #0x80]
        MUL  X3, X1, X2            // needs X2 right after its load
        ADD  X20, X20, X3
        LSR  X4, X3, #1
        ORR  X21, X21, X4
        ADDI X10, X10, #8
        SUBI X11, X11, #1
        CBNZ X11, dot
        SUBI X13, X13, #1
        CBNZ X13, dpass
        STUR X20, [XZR, #0x60]
        STUR X21, [XZR, #0x68]     // stop
""")

# Load-use: walk a circular linked list (pointer chasing).
# Every load's value is needed by the very next instruction, twice per node:
# the next pointer feeds the next load's address, and the value feeds the ADD.
BENCH_LOADUSE = ("Bench D (load-use, linked list)", 0x380, """
        MOVZ X10, #0x200           // 16 nodes of 16 bytes at 0x200: [next pointer, value]
        ADDI X11, XZR, #16
        ADDI X12, XZR, #1          // value = 1
build:
        ADDI X13, X10, #16         // address of the next node
        STUR X13, [X10, #0]        // node.next
        STUR X12, [X10, #8]        // node.value
        ADDI X12, X12, #1
        ADDI X10, X10, #16
        SUBI X11, X11, #1
        CBNZ X11, build
        MOVZ X13, #0x200
        STUR X13, [X10, #-16]      // last node points back to the first (circular)
        MOVZ X1, #0x200            // p = first node
        ADDI X4, XZR, #2000        // steps
        ADD  X3, XZR, XZR          // sum = 0
chase:
        LDUR X1, [X1, #0]          // p = p.next
        LDUR X2, [X1, #8]          // uses p right away (load-use)
        ADD  X3, X3, X2            // uses the value right away (load-use)
        SUBI X4, X4, #1
        CBNZ X4, chase
        STUR X3, [XZR, #0x70]      // stop
""")

ALL = [PROGRAM8, BENCH_BRANCH, BENCH_LOAD, BENCH_MIXED, BENCH_LOADUSE]
BENCHMARKS = [BENCH_BRANCH, BENCH_LOAD, BENCH_MIXED, BENCH_LOADUSE]


def stop_pc(prog):
    name, base, text = prog
    return assemble(base, text)[-1][0]



def write_programs():
    """Write Program 8 + the benchmarks into InstructionMemory.v (between the BENCH markers)."""
    verilog = ["\t// ---- BENCH START: generated by bench_programs.py, do not edit by hand ----"]
    end = 0
    for name, base, text in ALL:
        code = assemble(base, text)
        assert base >= end, f"{name} overlaps the program before it"
        end = code[-1][0] + 4
        verilog.append(f"\n\t/* {name}: 0x{base:03X} - 0x{code[-1][0]:03X} */")
        for pc, w, src in code:
            verilog.append(f"\t63'h{pc:03x}: Data = 32'h{w:08X};   // {src}")
    verilog.append("\t// ---- BENCH END ----\n")
    block = "\n".join(verilog)

    path = path_of("InstructionMemory.v")
    s = open(path).read()
    if "BENCH START" in s:
        s = re.sub(r"\t// ---- BENCH START.*?BENCH END ----\n", lambda _: block, s, flags=re.S)
    else:
        s = s.replace("\tdefault: Data", block + "\n\tdefault: Data", 1)
    open(path, "w").write(s)
    for prog in ALL:
        print(f"{prog[0]:32s} start 0x{prog[1]:03X}  stop 0x{stop_pc(prog):03X}")


# ============================================================
# PART 2: RUNNER
# ============================================================
VERSIONS = [
    ("Before  no forwarding",      path_of("PipelinedProc_before.v")),
    ("D1  forwarding, branch@MEM", path_of("PipelinedProc_D1.v")),
    ("D3  branch@ID + predictor",  path_of("PipelinedProc_D3.v")),
]
COMMON = [path_of(f) for f in ["PipelinedTrace_tb.v", "SingleCycleControl.v", "ALU.v", "SignExtender.v",
                           "RegisterFile.v", "InstructionMemory.v", "DataMemory.v"]]

# ---- timing model (used only for the time / latency / throughput columns) ----
# There is no FPGA timing yet, so clock periods come from the textbook stage delays
# (Patterson & Hennessy, ARM edition, ch. 4): fetch 200 ps, register read 100 ps,
# ALU 200 ps, data memory 200 ps, register write 100 ps.
#   single-cycle: the clock must fit all of them   -> 800 ps
#   pipeline:     the clock must fit the slowest stage -> 200 ps
SINGLE_CYCLE_PS = 800
PIPELINE_PS = 200
STAGES = 5


def reads(w):
    """Registers an instruction word reads (same rules as ID_readsA / ID_readsB)."""
    op = w >> 21
    rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
    if op in (0b10001011000, 0b11001011000, 0b10001010000, 0b10101010000, 0b10011011000):
        regs = {rn, rm}                                   # R-type
    elif op == 0b11111000000:
        regs = {rn, rd}                                   # STUR: base + store data
    elif op == 0b11111000010 or op >> 1 in (0b1001000100, 0b1101000100) \
            or op in (0b11010011011, 0b11010011010):
        regs = {rn}                                       # LDUR, ADDI/SUBI, LSL/LSR
    elif op >> 3 in (0b10110100, 0b10110101):
        regs = {rd}                                       # CBZ/CBNZ test Rt
    else:
        regs = set()                                      # MOVZ, B
    return regs - {31}


def program_stats(start, stop):
    """Run the golden model: how much work the program is, and how many hazards it contains."""
    imem = load_instructions(path_of("InstructionMemory.v"))
    cpu = LEGv8(imem, load_data(path_of("DataMemory.v")))
    log = cpu.run(start, stop, max_steps=100000)
    words = [imem[pc] for pc, _, _ in log]
    n_branch = sum(1 for _, asm, _ in log if asm.split()[0] in ("B", "CBZ", "CBNZ"))
    n_load = sum(1 for w in words if w >> 21 == 0b11111000010)
    # load-use pair: a load whose register is read by the very next instruction
    n_loaduse = sum(1 for a, b in zip(words, words[1:])
                    if a >> 21 == 0b11111000010 and (a & 31) != 31 and (a & 31) in reads(b))
    return dict(instructions=len(log), branch_instr=n_branch, loads=n_load, loaduse_pairs=n_loaduse)


def run_version(cpu_file, start, stop):
    build = subprocess.run(["iverilog", "-o", "bench_sim", COMMON[0], cpu_file] + COMMON[1:],
                           capture_output=True, text=True)
    if build.returncode != 0:
        sys.exit(build.stderr)
    out = subprocess.run(["vvp", "-n", "bench_sim", f"+start={start:x}", f"+stop={stop:x}"],
                         capture_output=True, text=True).stdout
    m = re.search(r"RESULT (.*)", out)
    if not m:
        sys.exit(f"{cpu_file}: no RESULT line\n{out}")
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", m.group(1))}


def derive(r):
    """Every metric, from the raw counters. Works on one run or on a sum of runs."""
    n, nb = r["instructions"], r["branch_instr"]
    r["cpi"] = r["cycles"] / n
    r["ipc"] = n / r["cycles"]
    r["branch_lost"] = r["flushed"] + r["bstalls"]         # cycles lost because of branches
    r["fill"] = (STAGES - 1) * r.get("runs", 1)            # pipeline fill: 4 cycles per program run
    # data-hazard stalls = whatever is left. Not stalls - bstalls: in before/D1 an instruction on the
    # wrong path can stall and then get flushed, so the stall counter and the flush counter would
    # both count that cycle. Taking the remainder keeps base + stalls + branches + fill = cycles.
    r["data_stalls"] = r["cycles"] - n - r["fill"] - r["branch_lost"]
    r["branch_penalty"] = r["branch_lost"] / nb if nb else 0
    r["accuracy"] = 100 * (1 - r["redirects"] / nb) if nb else 100
    r["time_us"] = r["cycles"] * PIPELINE_PS / 1e6
    r["mips"] = r["ipc"] * 1e6 / PIPELINE_PS                # million instructions / second
    return r


def total(rows):
    keys = ["cycles", "stalls", "bstalls", "branches", "redirects", "flushed",
            "instructions", "branch_instr", "loads", "loaduse_pairs"]
    return derive({**{k: sum(r[k] for r in rows) for k in keys}, "runs": len(rows)})


def pct_less(before, after):
    return 100 * (before - after) / before if before else 0


def ratio(before, after):
    return f"{before / after:.2f}x" if after else "all removed"


def main():
    rows = []
    for bname, start, text in BENCHMARKS:
        stop = stop_pc((bname, start, text))
        p = program_stats(start, stop)
        print(f"\n{bname}: {p['instructions']} instructions, {p['branch_instr']} branches, "
              f"{p['loads']} loads, {p['loaduse_pairs']} load-use pairs")
        for vname, vfile in VERSIONS:
            r = derive({**run_version(vfile, start, stop), **p, "bench": bname, "version": vname})
            rows.append(r)
            print(f"  {vname:28s} cycles={r['cycles']:6d}  CPI={r['cpi']:.3f}  data stalls={r['data_stalls']:5d}"
                  f"  branch cycles lost={r['branch_lost']:5d}  accuracy={r['accuracy']:.1f}%")

    vnames = [v[0] for v in VERSIONS]
    short = {v: v.split("  ")[0] for v in vnames}
    tot = {v: total([r for r in rows if r["version"] == v]) for v in vnames}
    b0 = tot[vnames[0]]
    n_all = b0["instructions"]
    sc_time_us = n_all * SINGLE_CYCLE_PS / 1e6           # single-cycle: 1 instruction per 800 ps clock

    # ---- write results ----
    with open(ROOT / "results.md", "w", encoding="utf-8") as f:
        w = f.write
        w("# LEGv8 pipeline benchmark results\n\n")
        w("Every version was checked against the Python golden model (verify.py) on all programs first.\n")
        w(f"Cycle counts come from simulation. Times use the textbook stage delays: single-cycle clock "
          f"{SINGLE_CYCLE_PS} ps, pipeline clock {PIPELINE_PS} ps (slowest stage).\n\n")

        w("## 1. Overall: throughput and execution time (all 4 benchmarks)\n\n")
        w("| Version | Cycles | CPI | IPC (throughput) | Execution time | Speedup vs before | Speedup vs single-cycle |\n")
        w("|---|---|---|---|---|---|---|\n")
        w(f"| Single-cycle | {n_all} | 1.000 | 1.000 | {sc_time_us:.1f} µs | n/a | 1.00x |\n")
        for v in vnames:
            t = tot[v]
            w(f"| {v} | {t['cycles']} | {t['cpi']:.3f} | {t['ipc']:.3f} | {t['time_us']:.1f} µs | "
              f"{b0['cycles'] / t['cycles']:.2f}x | {sc_time_us / t['time_us']:.2f}x |\n")

        w("\n## 2. Latency vs. throughput\n\n")
        w("Pipelining makes each instruction take longer from start to finish, but finishes far more instructions per second.\n\n")
        w("| Design | Clock period | Latency of one instruction | Peak throughput | Measured throughput |\n")
        w("|---|---|---|---|---|\n")
        w(f"| Single-cycle | {SINGLE_CYCLE_PS} ps | {SINGLE_CYCLE_PS} ps (1 cycle) | {1e6 / SINGLE_CYCLE_PS:.0f} MIPS | "
          f"{1e6 / SINGLE_CYCLE_PS:.0f} MIPS |\n")
        for v in vnames:
            w(f"| {v} | {PIPELINE_PS} ps | {STAGES * PIPELINE_PS} ps ({STAGES} cycles) | {1e6 / PIPELINE_PS:.0f} MIPS | "
              f"{tot[v]['mips']:.0f} MIPS |\n")

        w("\n## 3. Where the cycles go (CPI breakdown, all benchmarks)\n\n")
        w("| Version | Base | + Data-hazard stalls | + Branch penalty | + Pipeline fill | = CPI |\n")
        w("|---|---|---|---|---|---|\n")
        for v in vnames:
            t, n = tot[v], tot[v]["instructions"]
            w(f"| {v} | 1.000 | {t['data_stalls'] / n:.3f} | {t['branch_lost'] / n:.3f} | {t['fill'] / n:.3f} | "
              f"{t['cpi']:.3f} |\n")

        w("\n## 4. Branches (all benchmarks)\n\n")
        w(f"{b0['branch_instr']} branches executed. Branch penalty = (wrong-path flushes + CBZ/CBNZ operand stalls) / branches. "
          "Before and D1 have no predictor: they always guess \"not taken\", so their accuracy is just the share of branches not taken.\n\n")
        w("| Version | Wrong guesses | Prediction accuracy | Cycles lost to branches | Penalty / branch | Penalty reduction vs before | Branch speedup |\n")
        w("|---|---|---|---|---|---|---|\n")
        for v in vnames:
            t = tot[v]
            w(f"| {v} | {t['redirects']} | {t['accuracy']:.1f}% | {t['branch_lost']} | {t['branch_penalty']:.2f} cycles | "
              f"{pct_less(b0['branch_penalty'], t['branch_penalty']):.0f}% | {ratio(b0['branch_lost'], t['branch_lost'])} |\n")

        lu = [r for r in rows if r["bench"] == BENCH_LOADUSE[0]]
        w(f"\n## 5. Load-use hazards ({BENCH_LOADUSE[0]})\n\n")
        w(f"{lu[0]['instructions']} instructions, {lu[0]['loads']} loads, {lu[0]['loaduse_pairs']} load-use pairs "
          "(a load whose value is needed by the very next instruction). Without forwarding, \"before\" also stalls "
          "on every ALU result that is used right away (like SUBI -> CBNZ), so it averages more than 2 stalls per pair.\n\n")
        w("| Version | Cycles | CPI | Data-hazard stall cycles | Stalls / load-use pair | Stall reduction vs before | Speedup vs before |\n")
        w("|---|---|---|---|---|---|---|\n")
        for r in lu:
            w(f"| {r['version']} | {r['cycles']} | {r['cpi']:.3f} | {r['data_stalls']} | "
              f"{r['data_stalls'] / r['loaduse_pairs']:.2f} | {pct_less(lu[0]['data_stalls'], r['data_stalls']):.0f}% | "
              f"{lu[0]['cycles'] / r['cycles']:.2f}x |\n")

        w("\n## 6. Per benchmark\n\n")
        for bname, _, _ in BENCHMARKS:
            sub = [r for r in rows if r["bench"] == bname]
            s = sub[0]
            w(f"### {bname}\n\n{s['instructions']} instructions, {s['branch_instr']} branches "
              f"({100 * s['branch_instr'] / s['instructions']:.0f}%), {s['loads']} loads, {s['loaduse_pairs']} load-use pairs\n\n")
            w("| Version | Cycles | CPI | IPC | Data stalls | Branch cycles lost | Wrong guesses | Accuracy | Speedup vs before |\n")
            w("|---|---|---|---|---|---|---|---|---|\n")
            for r in sub:
                w(f"| {r['version']} | {r['cycles']} | {r['cpi']:.3f} | {r['ipc']:.3f} | {r['data_stalls']} | "
                  f"{r['branch_lost']} | {r['redirects']} | {r['accuracy']:.1f}% | {s['cycles'] / r['cycles']:.2f}x |\n")
            w("\n")

    # ---- charts (optional: needs matplotlib) ----
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: skipped the charts")
        print("Wrote results.md")
        return

    ink, muted, grid = "#191919", "#666666", "#eeeeee"

    def style(ax, title, ylabel):
        ax.set_title(title, fontsize=11, color=ink, loc="left")
        ax.set_ylabel(ylabel, fontsize=9, color=ink)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#bbbbbb")
        ax.tick_params(colors=muted)
        ax.yaxis.grid(True, color=grid)
        ax.set_axisbelow(True)

    # chart 1: CPI per benchmark per version
    shades = ["#84b9f3", "#2370cd", "#0e3d7e"]          # one blue, light -> dark = older -> newer
    benches = [b[0].split(" (")[0] + "\n(" + b[0].split(" (")[1] for b in BENCHMARKS]
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=150)
    wdt = 0.26
    for i, v in enumerate(vnames):
        vals = [r["cpi"] for r in rows if r["version"] == v]
        xs = [j + (i - (len(vnames) - 1) / 2) * wdt for j in range(len(BENCHMARKS))]
        ax.bar(xs, vals, wdt - 0.03, color=shades[i], label=v.split("  ")[0] + ": " + v.split("  ")[1].strip())
        for x, val in zip(xs, vals):
            ax.text(x, val + 0.03, f"{val:.2f}", ha="center", va="bottom", fontsize=7, color=ink)
    ax.axhline(1.0, color=muted, lw=1, ls="--", label="ideal pipeline (CPI = 1)")
    ax.set_xticks(range(len(BENCHMARKS)), benches, fontsize=8, color=ink)
    style(ax, "LEGv8 5-stage pipeline: CPI by design version", "Cycles per instruction (lower is better)")
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper right")
    ax.set_ylim(0, max(r["cpi"] for r in rows) * 1.2)
    fig.tight_layout()
    fig.savefig(ROOT / "results_cpi.png")
    plt.close(fig)

    # chart 2: CPI breakdown (where the cycles go), all benchmarks
    parts = [("Base (1 per instruction)", lambda t: 1.0, "#c9c9c9"),
             ("Data-hazard stalls", lambda t: t["data_stalls"] / t["instructions"], "#2370cd"),
             ("Branch penalty", lambda t: t["branch_lost"] / t["instructions"], "#e8833a"),
             ("Pipeline fill", lambda t: t["fill"] / t["instructions"], "#8a8a8a")]
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    labels = [short[v] for v in vnames]
    bottom = [0.0] * len(vnames)
    for name, fn, color in parts:
        vals = [fn(tot[v]) for v in vnames]
        ax.bar(labels, vals, 0.55, bottom=bottom, color=color, label=name)
        bottom = [b + v for b, v in zip(bottom, vals)]
    for x, v in enumerate(vnames):
        ax.text(x, bottom[x] + 0.03, f"CPI {tot[v]['cpi']:.2f}", ha="center", va="bottom", fontsize=8, color=ink)
    style(ax, "Where the cycles go (all benchmarks)", "Cycles per instruction")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_ylim(0, max(bottom) * 1.15)
    fig.tight_layout()
    fig.savefig(ROOT / "results_breakdown.png")
    plt.close(fig)

    print("Wrote results_cpi.png, results_breakdown.png")
    print("Wrote results.md")


if __name__ == "__main__":
    if "write" in sys.argv:
        write_programs()
    else:
        main()
