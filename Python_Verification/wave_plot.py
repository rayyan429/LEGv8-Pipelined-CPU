# wave_plot.py - draws a waveform (.vcd) as a clean PNG for the README
#
# Used by waves.py. Instead of a GTKWave screenshot it draws:
#   - 1-bit signals as high/low lines ("bit") or as 1/0 boxes ("flag")
#   - buses as labeled segments, in a readable form: hex, assembly for instructions,
#     names for ALU ops / opcodes / forwarding sources
#   - optional shaded spans for key events (a stall, a wrong guess, ...)
#   - several time windows side by side (e.g. one check from each case of a long testbench)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

from legv8_iss import LEGv8
from vcd import read_vcd, value_at, to_int

INK, MUTED, GRID = "#1f2328", "#6e7781", "#e6e8eb"
BUS_FILL, ONE_FILL, X_FILL = "#eaf2fc", "#b9d4f5", "#f3f4f6"
LINE = "#2370cd"
DPI = 160
VALUE_PT = 8                                   # font size of values inside the waveform

# ---------------- value formats ----------------
ALU_OPS = {0: "AND", 1: "ORR", 2: "ADD", 3: "SUB", 4: "MUL", 5: "PassB", 6: "LSL", 7: "LSR"}
SIGN_OPS = {0: "I-type", 1: "D-type", 2: "CB-type", 3: "B-type", 4: "MOVZ", 5: "shamt"}
FORWARD = {0: "reg file", 2: "EX/MEM", 1: "MEM/WB"}
BHT = {0: "00 strong not-taken", 1: "01 weak not-taken", 2: "10 weak taken", 3: "11 strong taken"}


def opcode_name(op):
    """11-bit opcode -> instruction name (same patterns as SingleCycleControl.v)."""
    table = [("11111000010", "LDUR"), ("11111000000", "STUR"), ("10001011000", "ADD"),
             ("11001011000", "SUB"), ("10001010000", "AND"), ("10101010000", "ORR"),
             ("10011011000", "MUL"), ("11010011011", "LSL"), ("11010011010", "LSR"),
             ("1001000100?", "ADDI"), ("1101000100?", "SUBI"), ("110100101??", "MOVZ"),
             ("000101?????", "B"), ("10110100???", "CBZ"), ("10110101???", "CBNZ")]
    bits = f"{op:011b}"
    for pattern, name in table:
        if all(p in "?" + b for p, b in zip(pattern, bits)):
            return name
    return "unsupported"


def disasm(word):
    """32-bit instruction -> assembly text, using the golden model's decoder."""
    if word == 0x8B1F03FF:
        return "NOP (bubble)"
    try:
        asm, _ = LEGv8({0: word}, {}).step()
    except RuntimeError:
        return f"{word:08X}"
    return asm.replace("X31", "XZR").replace(", LSL 0", "")


def fmt_value(value, kind, width):
    """(full text, short text to use if the full one doesn't fit)"""
    n = to_int(value)
    if n is None:
        return "x", "x"
    if kind == "hex":
        return f"0x{n:X}", f"{n:X}"
    if kind == "hex64":                       # full width, so random test values line up
        return f"{n:0{(width + 3) // 4}X}", None
    if kind in ("dec", "flag"):
        return str(n), str(n)
    if kind == "reg":
        name = f"X{n}" if n != 31 else "XZR"
        return name, name
    if kind == "asm":
        text = disasm(n)
        return text, text.split()[0]
    if kind == "aluop":
        return f"{n:04b} {ALU_OPS.get(n, '')}", ALU_OPS.get(n, f"{n:04b}")
    if kind == "opcode":
        name = opcode_name(n)
        return name, ("other" if name == "unsupported" else name)
    if kind == "signop":
        return f"{n:03b} {SIGN_OPS.get(n, '')}", SIGN_OPS.get(n, f"{n:03b}").replace("-type", "")
    if kind == "fwd":
        return FORWARD.get(n, f"{n:02b}"), f"{n:02b}"
    if kind == "bht":
        return BHT.get(n, f"{n:02b}"), f"{n:02b}"
    return str(n), str(n)


# ---------------- drawing ----------------
def render(vcd_path, out_png, signals, windows, title, clock=None, marks=(), width_in=12.0):
    """
    signals: [(full name in the vcd, label, format)]
    windows: [(t0, t1, caption or None)]             drawn left to right, with a gap between
    clock:   full name of a clock: draws a numbered grid line at each rising edge
    marks:   [(full name, test(value_int) -> bool, text, color)]  shades the spans where test is true;
             each mark's label gets its own line above the waveform
    """
    w = read_vcd(vcd_path)
    for name, _, _ in signals:
        if name not in w:
            raise KeyError(f"{name} not in {vcd_path}")

    span = sum(t1 - t0 for t0, t1, _ in windows)
    gap = span * 0.035 if len(windows) > 1 else 0
    offsets, x = [], 0.0
    for t0, t1, _ in windows:
        offsets.append(x)
        x += (t1 - t0) + gap
    total = x - gap

    rows = len(signals)
    has_caps = any(c for _, _, c in windows)
    # vertical layout above the first row (row r sits at y = -r):
    y_cycle = 0.75                                      # cycle numbers
    y_marks = [y_cycle + 0.45 + 0.4 * i for i in range(len(marks))]
    y_caps = (y_marks[-1] if marks else (y_cycle if clock else 0.3)) + 0.55
    y_title = (y_caps if has_caps else y_caps - 0.25) + 0.55
    fig_h = 0.42 * (rows + y_title + 0.6)
    fig, ax = plt.subplots(figsize=(width_in, fig_h), dpi=DPI)
    label_w = 0.17 * total                              # room for signal names on the left
    ax.set_xlim(-label_w, total * 1.005)
    ax.set_ylim(-rows + 0.35, y_title + 0.45)
    ax.axis("off")

    px_per_unit = (width_in * DPI * 0.98) / (total * 1.005 + label_w)
    char_px = VALUE_PT * 0.62 * DPI / 72

    def fits(text, dx):
        return text is not None and len(text) * char_px < dx * px_per_unit - 8

    for k, (t0, t1, cap) in enumerate(windows):
        ox = offsets[k]
        X = lambda t, ox=ox, t0=t0: ox + (t - t0)
        if cap:
            ax.text(X((t0 + t1) / 2), y_caps, cap, ha="center", va="center", fontsize=9.5,
                    color=INK, fontweight="bold")
        if k > 0:                                       # dashed separator between windows
            sx = ox - gap / 2
            ax.plot([sx, sx], [-rows + 0.4, y_caps - 0.25 if has_caps else 0.5], color=MUTED,
                    lw=0.8, ls=(0, (3, 3)))

        # clock grid: a line at each rising edge, cycles numbered between them
        if clock:
            edges = [t for t, v in w[clock] if v == "1" and t0 <= t <= t1]
            for i, t in enumerate(edges):
                ax.plot([X(t), X(t)], [-rows + 0.4, 0.5], color=GRID, lw=0.9, zorder=0)
                nxt = edges[i + 1] if i + 1 < len(edges) else t1
                if fits("00", nxt - t):
                    ax.text(X((t + nxt) / 2), y_cycle, str(i + 1), ha="center", va="center",
                            fontsize=7.5, color=MUTED)
            if edges:
                ax.text(X(t0), y_cycle, "cycle ", ha="right", va="center", fontsize=7.5, color=MUTED)

        # event shading
        for m, (name, test, text, color) in enumerate(marks):
            tr = w[name]
            times = sorted({t0} | {t for t, _ in tr if t0 < t < t1})
            spans, start = [], None
            for t in times:
                n = to_int(value_at(tr, t))
                on = n is not None and test(n)
                if on and start is None:
                    start = t
                if not on and start is not None:
                    spans.append((start, t)); start = None
            if start is not None:
                spans.append((start, t1))
            for a, b in spans:
                ax.add_patch(Rectangle((X(a), -rows + 0.4), b - a, rows + 0.1, color=color, alpha=0.13,
                                       lw=0, zorder=0))
                ax.text(X((a + b) / 2), y_marks[m], text, ha="center", va="center",
                        fontsize=8, color=color, fontweight="bold")

        # signals
        for r, (name, label, kind) in enumerate(signals):
            yc = -r
            tr = w[name]
            width = max((len(v) for _, v in tr), default=1)
            times = [t0] + [t for t, _ in tr if t0 < t < t1] + [t1]
            for a, b in zip(times, times[1:]):
                if b <= a:
                    continue
                v = value_at(tr, a)
                xa, xb = X(a), X(b)
                if kind == "bit":
                    n = to_int(v)
                    if n is None:
                        ax.add_patch(Rectangle((xa, yc - 0.25), b - a, 0.5, color=X_FILL, lw=0))
                        continue
                    y = yc + (0.25 if n else -0.25)
                    ax.plot([xa, xb], [y, y], color=LINE, lw=1.6, solid_capstyle="butt")
                    nxt = to_int(value_at(tr, b))
                    if b < t1 and nxt is not None and nxt != n:
                        ax.plot([xb, xb], [yc - 0.25, yc + 0.25], color=LINE, lw=1.6)
                    continue
                full, short = fmt_value(v, kind, width)
                e = min((b - a) * 0.25, total * 0.004)
                poly = [(xa, yc), (xa + e, yc + 0.27), (xb - e, yc + 0.27), (xb, yc),
                        (xb - e, yc - 0.27), (xa + e, yc - 0.27)]
                fill = X_FILL if full == "x" else (ONE_FILL if kind == "flag" and full == "1" else BUS_FILL)
                ax.add_patch(Polygon(poly, closed=True, facecolor=fill, edgecolor=LINE, lw=0.9))
                for text in (full, short):
                    if fits(text, b - a):
                        ax.text((xa + xb) / 2, yc, text, ha="center", va="center", fontsize=VALUE_PT,
                                family="monospace", color=MUTED if text == "x" else INK)
                        break

    for r, (_, label, _) in enumerate(signals):
        ax.text(-label_w * 0.04, -r, label, ha="right", va="center", fontsize=9, family="monospace", color=INK)
    ax.text(-label_w, y_title, title, ha="left", va="center", fontsize=11.5, color=INK, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.02)
    fig.savefig(out_png, facecolor="white")
    plt.close(fig)
