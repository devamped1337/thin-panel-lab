# Stage 6 · Tiled four-layout multiplication

On one i5-8350U, the final FP64 implementation more than doubled median throughput over [Stage 5](STAGE5.md) for prepared matrices. It won each of 28 comparisons with Stage 5 but lost each against the direct kernel and each against Intel's prepared JIT. The direct defaults remain unchanged.

[Exact implementation](tiled_four.py) · [FP64 implementation](Four6.cs) · [Ordered coefficients](stage6-proof.py) · [FP64 regression tests](stage6-smoke.ps1) · [Replay](stage6-check.py)

## Final comparison

All speedups are paired baseline time divided by candidate time. Each size and seed gets the median of six round ratios. Each width gets the median of those 14 scores. Higher than 1 favours the candidate. Each run measures both methods on the same data in the same process.

| FP64 columns | Prepared vs Stage 5 | Range | Rebuild + apply vs Stage 5 | Prepared vs direct | Prepared vs Intel |
|---:|---:|---:|---:|---:|---:|
| 2 | 2.274× | 1.37–3.00× | 5.451× | 0.381× | 0.212× |
| 8 | 2.241× | 1.80–3.14× | 5.092× | 0.200× | 0.211× |

[Final data](stage6-final.json) · [Benchmark](Stage6.cs) · [Runner](stage6-host.ps1)

Seven sizes (128, 240, 256, 432, 512, 1024, 1536), two independent seeds per size and width, reversing size order on the second pass. The final test uses fresh seeds on the same sizes used for development. Six rotating method permutations balance position and immediate predecessors. Each timed batch reuses inputs and records total stopwatch ticks and repetition count. Rebuild includes recomputing all matrix-dependent forms in preallocated storage. Geometry allocation, compilation and JIT plan creation are outside timing. The environment was Windows x64, i5-8350U, .NET 11 and oneMKL 2026.3 sequential LP64. Direct uses the Stage 5 four-row FMA loop for width 2 and the Stage 3 generator with its saved profile for width 8.

**Development results.** The [first version](stage6-fp.json) gained 1.76× and 1.31× over Stage 5 in prepared use, losing both width-eight tests at side 128. The next version pins the arrays, steps along packed coefficient strips and uses the same pair of vector loads to correct both block rows. On [two columns](stage6-strip2.json) and [eight columns](stage6-strip.json), it beat the first version by median factors of 1.39× and 1.69×, winning 14/14 each. These changes were measured together. The timings do not isolate the contribution of each change.

**Accuracy.** Each case checks exact small integers, random FP64 inputs, a different right-hand side on the same matrix, and an imbalance test against scalar fused multiply-add. For the final run the worst relative column 2-norm error across ordinary inputs was 3.02 × 10⁻¹⁵ or less. Scaling the first half of the columns by 2⁴⁰ gave worst error in the unscaled columns of 0.3614% for Stage 5 and 0.1716% for Stage 6. Direct agreed with the reference. Scaling sensitivity remains a practical problem.

## Where the work went

Let $s=abc$, $n=2s$. The four masks and the five bilinear products per common index are unchanged. The following counts describe the instrumented Python circuit, including accumulations into zero. Vector reductions and local accumulator merges in C# have a different addition count.

| At side 1024, a = b = c = 8 | Stage 5 | Stage 6 | Reduction |
|---|---:|---:|---:|
| Two-column products | 1,409,024 | 1,409,024 | 0% |
| Matrix preparation additions | 7,077,888 | 5,144,576 | 27.3% |
| Per-use additions and subtractions | 5,081,088 | 4,360,192 | 14.2% |
| Main C# plan arrays | 19.125 MiB | 10.844 MiB | 43.3% |

**Preparation.** A correction uses two sums. One runs over two column digits of a block with its row fixed. The other runs over two row digits of the partner block with its column fixed. The shared digit swaps places with the corresponding digit of the output row. That exchange is its own inverse, so a table of length $s(a+b+c)$ suffices to scatter the second sums. The test independently reconstructs all twelve directed pairs of buckets from the original index geometry.

For each of the $8s$ block rows and columns, reduce the last digit first in $s-ab$ additions. Reuse these partials for the first two margins in $ab-a$ and $ab-b$ additions. The last margin costs $s-c$. With the four-entry sums, preparation costs $3s^2+8s(2s+ab-a-b-c)$.

**Application.** Fix the first two row and column digits, leaving a $c$ by $c$ tile indexed by $k,w$. Layouts 0 and 3 have columns depending on $w$, while 1 and 2 depend on $k$. For either pair $i,j$, precompute $x_i+y_j$, $y_i+x_j$ and $y_i+y_j$. Combining those with the other pair's last sum forms the four multiplicands and the shared sum with five additions per cell. The four first-column updates cost four, forming the shared difference costs four and its row and column reductions cost two. Reuse those reductions for both row pairs. Each tile has $6c$ input additions and $4c$ output updates outside the cell loop. Including corrections and final differences the count is $15s^2+10s^2/c+8s(a+b+c)+4s$. When the two middle digits coincide, output rows overlap. Strip accumulators must be added into the updated outputs.

**Storage.** Stage 5 holds eight indices and five doubles per common index. Stage 6 keeps five doubles in consecutive strips, deriving addresses from the tile origin. With $t=s(a+b+c)$, the main arrays occupy $72s^2+96t$ vs $40s^2+72t$ bytes, including both new index tables. This is a layout calculation. It excludes headers, scratch arrays, inputs and outputs and does not measure cache misses or actual DRAM traffic. The C# workspace is mutable and intended for one caller at a time.

## Exact integers

CPython 3.12.10. One matrix of signed exact-length integers per case, fresh vectors in each of four balanced rounds. Each of the 80 results was compared with independent sums of products. Apply is measured immediately after preparation. Full includes creating the plan, using it once and releasing it. [Timing script](stage6-integers.py) · [Data](stage6-int.json)

| Side | Bits | Prep vs Stage 5 | Apply vs Stage 5 | Full vs Stage 5 | Full vs direct | Full vs pair |
|---:|---:|---:|---:|---:|---:|---:|
| 128 | 64 | 2.53× | 0.98× | 1.85× | 0.22× | 0.48× |
| 256 | 512 | 3.45× | 1.08× | 1.91× | 0.58× | 0.75× |
| 256 | 2048 | 1.96× | 0.97× | 1.09× | 1.13× | 0.96× |
| 256 | 4096 | 2.44× | 1.09× | 1.17× | 1.15× | 0.99× |
| 432 | 2048 | 2.21× | 0.92× | 1.06× | 1.09× | 0.97× |

Preparation won 20/20 rounds against Stage 5. Prepared performance was mixed. At 256 rows with 4096-bit integers the full path beat direct in four of four rounds but split 2–2 against pair. None of the full median ratios beat pair. With only four rounds per case, small differences are inconclusive. These are CPython comparisons, without a compiled multiprecision baseline.

## Reproduction

Run from the repository root. Python 3.12 with the standard library suffices to run the exact tests and replay the stored timings. The independent C# smoke test uses PowerShell 7.7 with .NET 11. It exercises 52 factorizations with final digit lengths 1 through 13, rebuilding and reusing plans, both widths and both implementations.

```powershell
python -B stage5-proof.py
python -B stage6-proof.py
python -B stage6-check.py
pwsh -NoProfile -File ./stage6-smoke.ps1
```

For new timings use [Stage 3 prerequisites](STAGE3.md) on Windows x64 with AVX2 and FMA. Run the pinned dependency fetchers only if needed. Execute each command separately and allow it to finish. Local results use fresh filenames and existing output files are protected.

```powershell
python -B stage6-integers.py
pwsh -NoProfile -File ./stage6-host.ps1
pwsh -NoProfile -File ./stage6-host.ps1 -Strip -Width 8
pwsh -NoProfile -File ./stage6-host.ps1 -Strip -Width 2
pwsh -NoProfile -File ./stage6-host.ps1 -Final
python -B stage6-check.py --int stage6-int-local.json --fp stage6-fp-local.json --strip2 stage6-strip2-local.json --strip8 stage6-strip8-local.json --final stage6-final-local.json
```
