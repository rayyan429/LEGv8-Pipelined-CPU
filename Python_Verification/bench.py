# bench.py - benchmarks every saved CPU version
#
#   python3 bench.py          -> measure every version on the 3 benchmarks
#   python3 bench.py write    -> (re)write Program 8 + the benchmarks into InstructionMemory.v
#
# Part 1: a tiny assembler + the benchmark programs, written as assembly instead of hex.
# Part 2: the runner. For each version x benchmark:
#   1. legv8_iss.py runs the program -> how many instructions it executes (the "work")
#   2. PipelinedTrace_tb.v runs it on that CPU -> cycles, stalls, branch redirects, flushes
#   3. CPI = cycles / instructions
# The single-cycle CPU always takes exactly 1 cycle per instruction (CPI = 1), but its
# clock has to be slow enough for a whole instruction; the pipeline's only needs one stage.
#
# Run verify.py first: speed numbers only mean something if every version is correct.
# Writes results.md (tables) and results_cpi.png (if matplotlib is installed).

import re
import subprocess
import sys
from legv8_iss import LEGv8, load_data, load_instructions
from paths import ROOT, src   # finds each file in its folder (ALU/, Pipeline/, ...)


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

ALL = [PROGRAM8, BENCH_BRANCH, BENCH_LOAD, BENCH_MIXED]
BENCHMARKS = [BENCH_BRANCH, BENCH_LOAD, BENCH_MIXED]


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

    path = src("InstructionMemory.v")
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
    ("Before  no forwarding",      src("PipelinedProc_before.v")),
    ("D1  forwarding, branch@MEM", src("PipelinedProc_D1.v")),
    ("D3  branch@ID + predictor",  src("PipelinedProc_D3.v")),
]
COMMON = [src(f) for f in ["PipelinedTrace_tb.v", "SingleCycleControl.v", "ALU.v", "SignExtender.v",
                           "RegisterFile.v", "InstructionMemory.v", "DataMemory.v"]]


def instruction_count(start, stop):
    cpu = LEGv8(load_instructions(src("InstructionMemory.v")), load_data(src("DataMemory.v")))
    log = cpu.run(start, stop, max_steps=100000)
    n_branch = sum(1 for _, asm, _ in log if asm.split()[0] in ("B", "CBZ", "CBNZ"))
    return len(log), n_branch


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


def main():
    rows = []
    for bname, start, _ in BENCHMARKS:
        stop = stop_pc((bname, start, _))
        n, nb = instruction_count(start, stop)
        print(f"\n{bname}: {n} instructions executed, {nb} of them branches ({100*nb/n:.0f}%)")
        base_cycles = None
        for vname, vfile in VERSIONS:
            r = run_version(vfile, start, stop)
            if base_cycles is None:
                base_cycles = r["cycles"]
            # branch cost = cycles lost because of branches (wrong-path flushes + waiting for
            # the CBZ/CBNZ register), averaged over every branch executed
            r.update(bench=bname, version=vname, instructions=n, branch_instr=nb,
                     cpi=r["cycles"] / n, speedup=base_cycles / r["cycles"],
                     branch_cost=(r["flushed"] + r["bstalls"]) / nb,
                     mispredict=100 * r["redirects"] / nb)
            rows.append(r)
            print(f"  {vname:28s} cycles={r['cycles']:6d}  CPI={r['cpi']:.3f}  stalls={r['stalls']:5d}"
                  f"  wrong guesses={r['redirects']:5d}  flushed={r['flushed']:5d}"
                  f"  cycles lost/branch={r['branch_cost']:.2f}  speedup vs before={r['speedup']:.2f}x")

    # ---- write results ----
    with open(ROOT / "results.md", "w") as f:
        f.write("# LEGv8 pipeline benchmark results\n\n")
        f.write("Every version was checked against the Python golden model (verify.py) on all programs first.\n\n")
        f.write("- **CPI** = cycles / instructions executed (single-cycle CPU: 1.000 by design, but its clock must fit a whole instruction; the real clock speeds come from the FPGA step)\n")
        f.write("- **Speedup** = cycles(before) / cycles(version): same program, same clock\n")
        f.write("- **Wrong guesses** = branches where fetch went the wrong way (before/D1 always guess \"not taken\")\n")
        f.write("- **Cycles lost / branch** = (wrong-path flushes + CBZ/CBNZ operand stalls) / branches\n\n")

        f.write("## Summary (all 3 benchmarks together)\n\n")
        f.write("| Version | Total cycles | CPI | Speedup vs before | Cycles lost / branch | Wrong-guess rate |\n")
        f.write("|---|---|---|---|---|---|\n")
        total_n = sum(r["instructions"] for r in rows if r["version"] == VERSIONS[0][0])
        total_b = sum(r["branch_instr"] for r in rows if r["version"] == VERSIONS[0][0])
        base = None
        for vname, _ in VERSIONS:
            sub = [r for r in rows if r["version"] == vname]
            cyc = sum(r["cycles"] for r in sub)
            lost = sum(r["flushed"] + r["bstalls"] for r in sub)
            wrong = sum(r["redirects"] for r in sub)
            base = base or cyc
            f.write(f"| {vname} | {cyc} | {cyc/total_n:.3f} | {base/cyc:.2f}x | {lost/total_b:.2f} | "
                    f"{100*wrong/total_b:.1f}% |\n")
        f.write(f"| Single-cycle (reference) | {total_n} | 1.000 | n/a (slower clock) | 0 | n/a |\n\n")

        for bname, _, _ in BENCHMARKS:
            sub = [r for r in rows if r["bench"] == bname]
            f.write(f"## {bname}\n\n{sub[0]['instructions']} instructions executed, "
                    f"{sub[0]['branch_instr']} branches ({100*sub[0]['branch_instr']/sub[0]['instructions']:.0f}%)\n\n")
            f.write("| Version | Cycles | CPI | Stall cycles (branch-operand) | Wrong guesses | Flushed | "
                    "Cycles lost / branch | Speedup vs before |\n")
            f.write("|---|---|---|---|---|---|---|---|\n")
            for r in sub:
                f.write(f"| {r['version']} | {r['cycles']} | {r['cpi']:.3f} | {r['stalls']} ({r['bstalls']}) | "
                        f"{r['redirects']} ({r['mispredict']:.1f}%) | {r['flushed']} | {r['branch_cost']:.2f} | "
                        f"{r['speedup']:.2f}x |\n")
            f.write("\n")

    # ---- chart (optional: needs matplotlib) ----
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        plt = None
    if plt:
        shades = ["#84b9f3", "#2370cd", "#0e3d7e"]   # one blue, light -> dark = older -> newer
        benches = [b[0].split(" (")[0] + "\n(" + b[0].split(" (")[1] for b in BENCHMARKS]
        fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
        w = 0.26
        for i, (vname, _) in enumerate(VERSIONS):
            vals = [r["cpi"] for r in rows if r["version"] == vname]
            xs = [j + (i - (len(VERSIONS) - 1) / 2) * w for j in range(len(BENCHMARKS))]
            bars = ax.bar(xs, vals, w - 0.03, color=shades[i], label=vname.split("  ")[0] + ": " + vname.split("  ")[1].strip())
            for x, v in zip(xs, vals):
                ax.text(x, v + 0.03, f"{v:.2f}", ha="center", va="bottom", fontsize=7, color="#191919")
        ax.axhline(1.0, color="#666666", lw=1, ls="--", label="ideal pipeline (CPI = 1)")
        ax.set_xticks(range(len(BENCHMARKS)), benches, fontsize=8, color="#191919")
        ax.set_ylabel("Cycles per instruction (lower is better)", fontsize=9, color="#191919")
        ax.set_title("LEGv8 5-stage pipeline: CPI by design version", fontsize=11, color="#191919", loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#bbbbbb")
        ax.tick_params(colors="#666666")
        ax.yaxis.grid(True, color="#eeeeee"); ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper right")
        ax.set_ylim(0, max(r["cpi"] for r in rows) * 1.18)
        fig.tight_layout()
        fig.savefig(ROOT / "results_cpi.png")
        print("Wrote results_cpi.png")

    print("Wrote results.md")


if __name__ == "__main__":
    if "write" in sys.argv:
        write_programs()
    else:
        main()
