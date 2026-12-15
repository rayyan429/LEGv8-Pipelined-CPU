# vcd.py - a small reader for .vcd waveform files (what $dumpvars writes)
#
#   w = read_vcd("forwarding.vcd")
#   w["PipelinedWave_tb.uut.stall"]  -> [(time, "0"), (time, "1"), ...]  every change, in order
#   value_at(w[name], t)             -> the value at time t ("x" before the first change)

def read_vcd(path):
    names = {}            # VCD short id -> list of full signal names (one id can have several)
    scope = []
    changes = {}          # full name -> [(time, value string)]
    t = 0
    with open(path) as f:
        tokens = iter(f.read().split())
    for tok in tokens:
        if tok == "$scope":
            next(tokens); scope.append(next(tokens)); next(tokens)          # type, name, $end
        elif tok == "$upscope":
            scope.pop(); next(tokens)
        elif tok == "$var":
            _kind, _width, ident, name = next(tokens), next(tokens), next(tokens), next(tokens)
            rest = next(tokens)
            if rest != "$end":                                               # "[63:0]" part
                next(tokens)
            full = ".".join(scope + [name])
            names.setdefault(ident, []).append(full)
            changes[full] = []
        elif tok.startswith("$"):                                            # other sections: skip to $end
            if tok not in ("$dumpvars", "$end", "$dumpall", "$dumpon", "$dumpoff"):
                while next(tokens) != "$end":
                    pass
        elif tok[0] == "#":
            t = int(tok[1:])
        elif tok[0] in "bBrR":                                               # vector: b0101 id
            value, ident = tok[1:], next(tokens)
            for n in names.get(ident, []):
                changes[n].append((t, value))
        elif tok[0] in "01xXzZ":                                             # 1 bit: 1id
            for n in names.get(tok[1:], []):
                changes[n].append((t, tok[0]))
    return changes


def value_at(trace, t):
    v = "x"
    for time, value in trace:
        if time > t:
            break
        v = value
    return v


def to_int(value):
    """Binary string -> int, or None if it has x/z bits."""
    v = value.lower()
    if "x" in v or "z" in v:
        return None
    return int(v, 2)
