# LEGv8 pipeline benchmark results

Every version was checked against the Python golden model (verify.py) on all programs first.
Cycle counts come from simulation. Times use the textbook stage delays: single-cycle clock 800 ps, pipeline clock 200 ps (slowest stage).

## 1. Overall: throughput and execution time (all 3 benchmarks)

| Version | Cycles | CPI | IPC (throughput) | Execution time | Speedup vs before | Speedup vs single-cycle |
|---|---|---|---|---|---|---|
| Single-cycle | 30226 | 1.000 | 1.000 | 24.2 µs | n/a | 1.00x |
| Before  no forwarding | 72441 | 2.397 | 0.417 | 14.5 µs | 1.00x | 1.67x |
| D1  forwarding, branch@MEM | 51069 | 1.690 | 0.592 | 10.2 µs | 1.42x | 2.37x |
| D3  branch@ID + predictor | 40651 | 1.345 | 0.744 | 8.1 µs | 1.78x | 2.97x |

## 2. Latency vs. throughput

Pipelining makes each instruction take longer from start to finish, but finishes far more instructions per second.

| Design | Clock period | Latency of one instruction | Peak throughput | Measured throughput |
|---|---|---|---|---|
| Single-cycle | 800 ps | 800 ps (1 cycle) | 1250 MIPS | 1250 MIPS |
| Before  no forwarding | 200 ps | 1000 ps (5 cycles) | 5000 MIPS | 2086 MIPS |
| D1  forwarding, branch@MEM | 200 ps | 1000 ps (5 cycles) | 5000 MIPS | 2959 MIPS |
| D3  branch@ID + predictor | 200 ps | 1000 ps (5 cycles) | 5000 MIPS | 3718 MIPS |

## 3. Where the cycles go (CPI breakdown, all benchmarks)

| Version | Base | + Data-hazard stalls | + Branch penalty | + Pipeline fill | = CPI |
|---|---|---|---|---|---|
| Before  no forwarding | 1.000 | 0.807 | 0.590 | 0.000 | 2.397 |
| D1  forwarding, branch@MEM | 1.000 | 0.100 | 0.590 | 0.000 | 1.690 |
| D3  branch@ID + predictor | 1.000 | 0.100 | 0.245 | 0.000 | 1.345 |

## 4. Branches (all benchmarks)

6584 branches executed. Branch penalty = (wrong-path flushes + CBZ/CBNZ operand stalls) / branches. Before and D1 have no predictor: they always guess "not taken", so their accuracy is just the share of branches not taken.

| Version | Wrong guesses | Prediction accuracy | Cycles lost to branches | Penalty / branch | Penalty reduction vs before | Branch speedup |
|---|---|---|---|---|---|---|
| Before  no forwarding | 5941 | 9.8% | 17823 | 2.71 cycles | 0% | 1.00x |
| D1  forwarding, branch@MEM | 5941 | 9.8% | 17823 | 2.71 cycles | 0% | 1.00x |
| D3  branch@ID + predictor | 821 | 87.5% | 7405 | 1.12 cycles | 58% | 2.41x |

## 5. Load-use hazards (Bench B (load-heavy array sum))

10006 instructions, 1920 loads, 1920 load-use pairs (a load whose value is needed by the very next instruction). Without forwarding, "before" also stalls on every ALU result that is used right away (like SUBI -> CBNZ), so it averages more than 2 stalls per pair.

| Version | Cycles | CPI | Data-hazard stall cycles | Stalls / load-use pair | Stall reduction vs before | Speedup vs before |
|---|---|---|---|---|---|---|
| Before  no forwarding | 23786 | 2.377 | 7926 | 4.13 | 0% | 1.00x |
| D1  forwarding, branch@MEM | 17780 | 1.777 | 1920 | 1.00 | 76% | 1.34x |
| D3  branch@ID + predictor | 14007 | 1.400 | 1920 | 1.00 | 76% | 1.70x |

## 6. Per benchmark

### Bench A (branch-heavy loops)

10036 instructions, 3400 branches (34%), 0 loads, 0 load-use pairs

| Version | Cycles | CPI | IPC | Data stalls | Branch cycles lost | Wrong guesses | Accuracy | Speedup vs before |
|---|---|---|---|---|---|---|---|---|
| Before  no forwarding | 26187 | 2.609 | 0.383 | 7480 | 8667 | 2889 | 15.0% | 1.00x |
| D1  forwarding, branch@MEM | 18707 | 1.864 | 0.536 | 0 | 8667 | 2889 | 15.0% | 1.40x |
| D3  branch@ID + predictor | 14123 | 1.407 | 0.711 | 0 | 4083 | 683 | 79.9% | 1.85x |

### Bench B (load-heavy array sum)

10006 instructions, 2012 branches (20%), 1920 loads, 1920 load-use pairs

| Version | Cycles | CPI | IPC | Data stalls | Branch cycles lost | Wrong guesses | Accuracy | Speedup vs before |
|---|---|---|---|---|---|---|---|---|
| Before  no forwarding | 23786 | 2.377 | 0.421 | 7926 | 5850 | 1950 | 3.1% | 1.00x |
| D1  forwarding, branch@MEM | 17780 | 1.777 | 0.563 | 1920 | 5850 | 1950 | 3.1% | 1.34x |
| D3  branch@ID + predictor | 14007 | 1.400 | 0.714 | 1920 | 2077 | 65 | 96.8% | 1.70x |

### Bench C (mixed dot product)

10184 instructions, 1172 branches (12%), 2176 loads, 1088 load-use pairs

| Version | Cycles | CPI | IPC | Data stalls | Branch cycles lost | Wrong guesses | Accuracy | Speedup vs before |
|---|---|---|---|---|---|---|---|---|
| Before  no forwarding | 22468 | 2.206 | 0.453 | 8974 | 3306 | 1102 | 6.0% | 1.00x |
| D1  forwarding, branch@MEM | 14582 | 1.432 | 0.698 | 1088 | 3306 | 1102 | 6.0% | 1.54x |
| D3  branch@ID + predictor | 12521 | 1.229 | 0.813 | 1088 | 1245 | 73 | 93.8% | 1.79x |

