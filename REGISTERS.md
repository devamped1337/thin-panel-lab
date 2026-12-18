# Two rows per update in thin matrix multiplication

**For reproducible paired results, group two rows together.** Keeping the 16 × 16 tile fixed, the grouped version ran faster in 23 of 24 cases, with a 1.30× median speedup and bit-for-bit agreement. Direct4 remains the faster choice for these dense, eight-column Float64 products on the i5-8350U.

## Saving writes

In the [previous loop](TILES.md), edge (i,j) reads the eight outputs of row j, updates them and stores them. Edge (i+1,j) later repeats that work. [Registers.cs](Registers.cs) holds row j across both updates. The internal edge (i,i+1) goes between the two diagonal steps so each output receives its contributions in the original order.

For the unblocked packed layout, the old loop writes n(n+1)/2 eight-double output rows. The grouped version writes n(n+2)/4. At n = 1,024 this is **524,800 → 262,656** row stores, excluding the common initial clear. These are counts in the source loops. Actual cache traffic, register spills and machine instructions were not measured. The tiled loop also stores partial rows at tile boundaries.

| Original → candidate | Median original time / candidate time | Candidate wins |
|---|---:|---:|
| Tile 16 → two rows, tile 16 | 1.301× | 23/24 |
| Tile 16 → two rows, tile 32 | 1.274× | 24/24 |
| Tile 16 → two rows, tile 64 | 1.213× | 21/24 |
| Packed2 → two rows, packed | 1.166× | 22/24 |
| Direct4 → Direct6 | 1.024× | 15/24 |

Direct6 keeps six rows of accumulators and uses a one-row tail. Its small and inconsistent advantage gives little reason to change the default control.

## Sharing the same sum between two rows

[Shared.cs](Shared.cs) also tries a change to the [paired identity](METHOD.md). For an edge with i < j, write a = A[i,j], b = A[j,i] and use the existing three products

```text
p = a (x[j] + y[i])
q = b (x[i] + y[j])
r = (a - b) (y[j] - y[i])
```

Originally the two raw accumulators receive (p, q+r) at i and (q, p+r) at j. Their sum increases by **h = p+q+r at both endpoints**. Keep the first raw accumulator U and the sum H instead. The loop computes h with one fused multiply-add, using p+q as its addend. The diagonal g = A[i,i](x[i]+y[i]) contributes g to U and 2g to H. With row and column sums R and L, recover the result using

```text
first[i]  = U[i] - R[i] y[i]
second[i] = H[i] - first[i] - L[i] (x[i] + y[i])
```

Substituting H = U + W gives the original second output W + R y − L(x+y) componentwise. This keeps the same number of products. It folds one multiply and add into an FMA per off-diagonal edge and adds one doubling per diagonal. Forming H and subtracting the first result changes the floating-point rounding.

The second sweep uses a dedicated packed two-row loop for both formulas. Suffix 2 stores the two matrix entries per edge. Suffix 3 also stores their difference.

| Comparison | Median speedup | Candidate wins |
|---|---:|---:|
| Old Packed2 → total2, all changes together | 1.256× | 24/24 |
| ordinary2 → total2, formula alone in matched loops | 1.082× | 18/24 |
| ordinary3 → total3, formula alone in matched loops | 1.041× | 14/24 |
| total2 → total3, cache the difference | 0.954× | 5/24 |
| total2 → Direct4 | 1.783× | 24/24 |

### At 1,024 rows, the extra arithmetic change usually lost

Times in milliseconds per preprocessed panel. The shared sum beat the matched ordinary formula on only one seed here. Comparing it with the original single-row kernel alone would hide that result.

| Seed | Direct4 | Old Packed2 | ordinary2 | total2 |
|---:|---:|---:|---:|---:|
| 62731 | 1.071 | 2.392 | 1.914 | 2.002 |
| 62832 | 1.126 | 2.504 | 1.825 | 1.850 |
| 72148 | 1.626 | 3.450 | 3.261 | 2.823 |
| 72249 | 1.299 | 3.070 | 2.408 | 2.562 |

## Accuracy under unequal column scales

On balanced random inputs the largest relative error for total2 across the two four-column output groups was 3.46 × 10⁻¹⁵ against Direct4. For each group the metric divides the Frobenius norm of the error by the norm of that group's reference result. This stops the larger group masking errors in the smaller one.

We also drew integer entries from −7 through 7 and multiplied one four-column group by a power of two. Direct4 gives an exact reference on these cases because each column has one common binary scale and each unscaled partial sum is bounded by 49n. The 100 tests span five sizes, four seeds and binary exponent differences −44, −32, 0, 32 and 44.

| Method | Worst relative group error |
|---|---:|
| Ordinary paired | 1.2865% |
| Shared sum | 2.0830% |
| Shared sum with automatic scaling | 0 in all 100 cases |

The diagnostic finds the largest absolute entry of each input column, divides that column by the corresponding power of two, multiplies, then reverses the scaling on each output. Scaling was tested separately and its cost is excluded from all timings. The integer test family is especially friendly to binary scaling. These results give no general guarantee for ill-conditioned, overflowing or subnormal inputs.

## Reproduce

Run each script in a fresh PowerShell process with AVX2 and FMA. The recorded environment used PowerShell 7.7.0 and .NET 11.0.0. Node.js checks the [saved logs](register-samples.json) without recompiling the kernels.

```powershell
node register-check.cjs
pwsh -NoProfile -File ./run-registers.ps1 -StartSeed 41021 -OutFile r1.json
pwsh -NoProfile -File ./run-registers.ps1 -StartSeed 81936 -OutFile r2.json
pwsh -NoProfile -File ./run-shared.ps1 -StartSeed 62731 -OutFile s1.json
pwsh -NoProfile -File ./run-shared.ps1 -StartSeed 72148 -OutFile s2.json
node register-check.cjs s1.json
```

Each pass covers two seeds and sizes 128, 256, 504, 512, 1,000 and 1,024, reversing size order on the second seed. The first experiment adds 12 untimed sizes per seed for tails, small matrices and partial tiles. The runners perform correctness checks before timing. They rotate eight methods across 16 rounds with calibrated repetitions and reverse the rotation direction halfway through. Each method occupies each position twice.

The archive contains two passes of each experiment. The scaling diagnostic was added after timing, rerun on the same 100 inputs and joined only after checking that all original errors matched. The [checker](register-check.cjs) validates coverage, timing values, medians and the recorded errors. It accepts the archive or one fresh runner file. The C# scripts perform the actual output comparisons.

Each table uses the median of 24 within-case ratios of median times. The 6,144 timings come from one laptop under normal background activity. They exclude packing, allocation and column scaling. See the [batch study](TILES.md) for the separate impact of packing in earlier kernels. No speedups from different tables should be multiplied together.
