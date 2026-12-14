# paths.py - finds the Verilog files across the repo's folders (ALU/, Pipeline/, Memory/, ...)
# so verify.py and bench.py can be run from anywhere.

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # repo root


def src(name):
    """Full path of a source file by its file name, e.g. src("ALU.v") -> <repo>/ALU/ALU.v"""
    matches = sorted(ROOT.glob(f"*/{name}"))
    if not matches:
        raise FileNotFoundError(f"{name} not found in any folder under {ROOT}")
    return str(matches[0])
