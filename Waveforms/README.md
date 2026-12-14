# Waveforms

## pipeline/
| File | Program | What it shows |
|---|---|---|
| `forwarding.png` | Program 3 (MUL), 0x58–0x60 | A result goes straight to the next instruction, no waiting |
| `load_use_stall.png` | Program 7, 0xBC–0xD0 | The CPU waits exactly 1 cycle and inserts a bubble |
| `branch_prediction.png` | Program 5 (CBNZ loop), 0x70–0x84, on D3 | The predictor learns the loop: first iteration wrong, then right |

## unit/
Waveforms from the unit testbenches: ALU, control, NextPC, register file, sign extender.
The raw `.vcd` dumps are in each module's folder and open in GTKWave.
