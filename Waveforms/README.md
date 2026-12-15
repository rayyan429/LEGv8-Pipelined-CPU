# Waveforms

## pipeline/
| File | Program | What it shows |
|---|---|---|
| `forwarding.png` | Program 3 (MUL), 0x58–0x60 | A result goes straight to the next instruction, no waiting |
| `load_use_stall.png` | Program 7, 0xBC–0xD0 | The CPU waits exactly 1 cycle and inserts a bubble |
| `branch_prediction.png` | Program 5 (CBNZ loop), 0x70–0x84, on D3 | The predictor learns the loop: first iteration wrong, then right |

## unit/
| File | Testbench |
|---|---|
| `alu.png`, `alu_edge.png` | ALU_tb.v |
| `control.png` | SingleCycleControl_tb.v |
| `nextpc.png` | NextPClogic_tb.v |
| `registerfile.png` | RegisterFile_tb.v |
| `signext.png` | SignExtender_tb.v |

All of these are drawn from the simulation by `waves.py`. Make any of them with `python3 waves.py <name>` from `Python_Verification/` (see the main README, How to Run, step 5).
