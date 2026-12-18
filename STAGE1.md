# Stage 1 · 200 unseen sizes against Intel oneMKL JIT

**U4 won 179 of 200 dimensions at a median 1.0276× speedup** on one Core i5-8350U. It passed the [predeclared rule](STAGE1-PLAN.md) with complete coverage. The majority of size scores exceeded one and the median favored U4 in both memory layouts. Intel won 21 sizes. No ties or JIT fallbacks occurred.

[Per-size results](stage1-scores.csv) · [Raw timing checker](stage1-check.cjs) · [Assembly generator](stage1.py)

| Fixed-input comparison | U4 wins | Median Intel time / U4 time |
|---|---:|---:|
| Combined score across both layouts | 179/200 | 1.0276 |
| Aligned starts | 162/200 | 1.0158 |
| Offset starts | 174/200 | 1.0389 |
| U4 on the outside of each block only | 153/200 | 1.0213 |
| U4 in the middle of each block only | 166/200 | 1.0345 |
| Identical U4 code in both roles | 89/200 | 0.9965 |

U4 won **both layouts at 142 sizes**. Intel won both at 120, 139, 557, 572, 694 and 867. The other 52 split by layout. In the combined scores, 132 U4 wins and seven Intel wins exceeded 1.02× in the winner's direction. At 33 sizes the faster side led by at most 1.01×.

The identical-code comparison gives a sense of measurement variation. Its median gap was 2.36%, taking the larger of each control ratio and its reciprocal, then subtracting one. Only four control blocks contribute per case, versus 12 real ones. A small lead at any single size deserves caution. The aggregate direction held under both timing orders, both layouts and each of the five size bands. A larger relative lead with offset starts does not mean deliberately misaligning data improves absolute performance.

## Where Intel won

| Dimension class | U4 wins | Median speedup |
|---|---:|---:|
| Prime | 44/50 | 1.0317× |
| Odd composite | 46/50 | 1.0245× |
| Even, remainder 2 modulo 4 | 46/50 | 1.0284× |
| Multiple of 4 | 43/50 | 1.0294× |

| Size band | U4 wins | Median speedup |
|---|---:|---:|
| 65–191 | 30/40 | 1.0181× |
| 192–383 | 38/40 | 1.0363× |
| 384–639 | 36/40 | 1.0295× |
| 640–1023 | 36/40 | 1.0339× |
| 1024–1535 | 39/40 | 1.0257× |

Ten of the 21 Intel wins came in the smallest band. The largest reversal came at 1453, where the aligned score was 0.8123 and the offset score was 1.0222. The combined 0.9113 was the lowest on the grid. The highest was 1.0993 at 838. These extremes warrant retesting before choosing a kernel by size.

Intel's complete list of fixed-input wins was 67, 76, 91, 100, 102, 103, 120, 139, 181, 188, 244, 255, 446, 476, 557, 572, 694, 747, 758, 867 and 1453.

## Separate rotating trial

U4 won 32/36 sizes with a median 1.0246× ratio and won both layouts at 27. Intel won the combined score at 457, 643, 887 and 1214. The control favored the nominal U4 side at 24/36 with a median ratio of 1.0124 and median gap of 3.47%. This smaller subset shows more control variation. Keep it separate from the primary result.

## Validation and limits

All 4,648,352 U4 output values checked across 472 cases matched the scalar fused result bit for bit. The maximum Intel relative Frobenius error was below 1.17e-16. The harness verified input hashes and output guard regions. The Node checker verified 30,208 individual timing samples. A second calculation in Python agreed on all 236 combined scores. There was no precision change, and the algorithm still takes quadratic work for eight columns.

The system ran Windows x64, .NET 11.0.0, PowerShell 7.7.0 and oneMKL 2026.3 build 20261215. These results apply to this processor, input distribution, width and one-thread setup. Cases share the same machine and are not independent trials. Test a real workload before replacing a library call.

## Method

The [test plan](STAGE1-PLAN.md) and [grid](stage1-grid.json) were committed before timing. The sample deliberately gives equal weight to four arithmetic classes within five size bands. Its win rate describes this grid. An application with a different distribution of sizes can see a different result.

[stage1.py](stage1.py) generates one Windows x64 entry point per size. As in [the original kernel](NATIVE.md), six rows share a pair of four-double B loads per inner step, with four steps per loop. For a partial inner loop the generator emits the final one to three steps in order. A remainder of one, two or three rows borrows six rows from the main loop, producing groups of 4+3, 4+4 or 5+4. Four and five remaining rows run directly. All 12 residues modulo 12 occur in the sample. No per-size search, padding of the logical matrices or accuracy tradeoff was used.

Each case computes row-major FP64 A[n,n] times B[n,8] into C[n,8]. The two layouts use identical random values at the same n and reuse policy. A/B/C start at 0/0/0 or 8/24/56 bytes modulo 64. These are base addresses. Odd row strides still change alignment from row to row within A. Both implementations use exactly the same pointers in each case. Rotating cases cycle through at least 24 MiB of A entries with corresponding B and C buffers. Each size appears in both layouts in separate processes with reversed case order. Only the 36 specified sizes appear in both reuse policies.

[Stage1.cs](Stage1.cs) checks oneMKL's sequential LP64 setting and requires a successful generated kernel for a scored case. The comparison includes prebound native pointer calls and the batch loop on both sides. It excludes generation, loading, plan creation and destruction, buffer preparation, correctness checks and warm-up. This is a kernel comparison. The earlier eight-size study used a checked C# wrapper and a different timing design, so the two win rates are not directly comparable.

Six blocks time U4–Intel–Intel–U4 and six reverse that order. Four additional control blocks assign both roles to the same U4 delegate. The runner shuffles the 16 blocks and saves all four clock readings in each. A block ratio divides total Intel ticks by total U4 ticks. Each case uses the median of its 12 real ratios. A dimension score is the geometric mean of its two layout ratios. A score above one favors U4. Percentages are 100 times the excess ratio over one. Control scores use the same calculation on the four control blocks. No timing outliers are removed.

The initial launch stopped before saving the first batch because PowerShell failed to enumerate CPU registry values. The runner now reads only the CPU name before timing. Both complete passes started from scratch with the frozen grid, generator and scoring.

## Reproduce and inspect

Run from the repository root with a recent Node.js. The CSV has one row per dimension and reuse policy. The outer and inner columns use only the blocks where U4 ran in the first and last positions or the two middle positions, respectively.

```sh
node stage1-test.cjs
node stage1-check.cjs
node stage1-check.cjs stage1-raw --csv
```

The [checker](stage1-check.cjs) reconstructs the grid, pass order, seeds, phases, counts, metadata consistency, error limits and block scores. It cannot independently verify the execution environment or numerical results from clock ticks. The raw files are [1A](stage1-raw-1-1.json), [1B](stage1-raw-1-2.json), [2A](stage1-raw-2-1.json) and [2B](stage1-raw-2-2.json).

To rerun on Windows x64 with AVX2 and FMA, Python 3.10+ and PowerShell 7.7, use the following commands. Each pass needs unused filenames. The scripts use the pinned dependencies from the previous experiment. The assembly exports require valid pointers and the exact dimensions they were generated for.

```powershell
python fetch-zig.py
python fetch-mkl.py
pwsh -NoProfile -File ./build-stage1.ps1
pwsh -NoProfile -File ./run-stage1.ps1 -Pass 1
pwsh -NoProfile -File ./run-stage1.ps1 -Pass 2
node stage1-check.cjs stage1-local
```
