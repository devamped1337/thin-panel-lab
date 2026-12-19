# How much does a second copy of the matrix buy?

The [next experiment](REGISTERS.md) groups two rows together and tests how sharing an intermediate sum affects speed and accuracy.

**Direct4 won all 96 timed batch rounds** on this i5-8350U. For the [paired algorithm](METHOD.md), a 16 × 16 tile made the 1,024-row calculation 2.41–2.63× as fast as the same loop without blocking. It also eliminated the extra matrix-sized buffer used by [Packed2](LAYOUT.md).

## What changes in the loop

Each off-diagonal pair needs both A[i,j] and A[j,i]. Traversing an entire row walks down a column of the matrix for the opposite entries. A tile limits that walk to a short stretch and reuses nearby entries before moving on. The code visits each pair once and keeps the addition order for each output row. Both the tiled loop and its unblocked control form the difference on demand.

For an n × n matrix and eight right-hand sides, the tiled method keeps **2n doubles** for row and column sums. Packed2 also keeps n(n−1) doubles for opposite entries. At n = 1,024 that is **16 KiB versus 8,200 KiB** of algorithm-specific storage. Both use the same input and output dimensions. The comparison counts arrays needed by each kernel in isolation. The harness allocates the reference buffers as well.

### One panel with setup already done

Median milliseconds for one 1,024 × 1,024 by 1,024 × 8 product. The speedup divides the unblocked time by the tiled time in the same case.

| Pass | Seed | Direct4 | Packed2 | Unblocked | Tile 16 | Speedup |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31415 | 0.828 | 1.963 | 6.666 | 2.644 | 2.52× |
| 1 | 57642 | 0.872 | 2.223 | 6.756 | 2.803 | 2.41× |
| 2 | 31415 | 1.200 | 2.704 | 7.293 | 2.772 | 2.63× |
| 2 | 57642 | 0.920 | 2.553 | 7.371 | 3.047 | 2.42× |

Tile 16 beat its unblocked control in 23 of the 24 size/seed/pass cases. At n = 1,000 the gain was only 1.27–1.48×. The large gain at 1,024 depends on the unusually slow unblocked case. Even there Tile 16 took 2.31–3.31× as long as Direct4. Blocking Direct4 over 128 columns lost to ordinary Direct4 in all four 1,024-row cases.

### Same data, different distance between rows

A separate test kept the logical matrix at 1,000 × 1,000 and changed only the physical row spacing in a pinned buffer. It tested 13 spacings from 1,000 to 1,048 doubles, including 1,023, 1,024 and 1,025. Padding was filled with NaNs. The benchmark recopied each layout and checked the results before starting the timer.

The 8,192-byte stride (1,024 doubles) gave the slowest unblocked median in **all four sweeps**. Adding just one double to that stride gave a 1.36–1.60× speedup. At the 8,192-byte stride a 32 × 32 tile gave a 1.93–2.61× speedup. This isolates a sensitivity to row layout. Identifying the specific cache or translation mechanism would require more evidence.

## What happens when setup counts?

For each batch we reuse one matrix across distinct eight-column panels. Direct4 uses the original matrix. Packed2 packs it once. The third method computes sums separately once. The fused method computes the sums while multiplying the first panel and reuses them for all remaining panels. The two unpacked methods use 16 × 16 tiles, selected after pass 1. All four methods reuse an output buffer. Timings include preparation for each batch and exclude allocation, random input generation and correctness checks.

Median milliseconds **per whole batch**, n = 1,024. The last column counts rounds in which fused took less time than packing plus application.

| Panels | Seed | Direct4 | Packed2 | Separate sums | Fused | Fused wins |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31415 | 1.285 | 17.020 | 6.519 | 4.996 | 8/8 |
| 1 | 57642 | 1.340 | 12.465 | 7.270 | 5.828 | 8/8 |
| 8 | 31415 | 12.028 | 34.290 | 42.879 | 31.055 | 6/8 |
| 8 | 57642 | 8.746 | 30.224 | 28.473 | 29.264 | 3/8 |
| 32 | 31415 | 44.847 | 109.392 | 161.204 | 134.364 | 0/8 |
| 32 | 57642 | 38.680 | 91.119 | 112.607 | 130.706 | 1/8 |

Fusing won against packing in 16/16 rounds for one panel, 9/16 for eight and 1/16 for 32. The eight-panel medians favour fusion, but the two seeds disagree on which wins more rounds. The measurements do not pin down a precise crossover. At n = 512, the two 32-panel medians split between packing and fusion. The checker prints both sizes.

## Reproduce

Run from this directory with Node.js to verify the saved [measurements](tile-samples.json). To time the [kernels](Tiles.cs), use a fresh PowerShell process with AVX2 and FMA available. This machine ran PowerShell 7.7.0 and .NET 11.0.0.

```powershell
node tile-check.cjs
pwsh -NoProfile -File ./run-tiles.ps1 -OutFile tiles-local.json
node tile-check.cjs tiles-local.json
```

- Pass 1 contains the grid and stride sweeps. Pass 2 repeats them and adds the batch tests. The runner produces one file in the pass 2 format. Choose a new output name for each run.
- Grid measurements rotate 12 methods through 12 rounds with calibrated repetitions. The grid includes both setup timings and a separate sums-plus-tile-32 measurement. Each stride sweep rotates 13 spacings through 13 rounds and alternates which kernel runs first. Each batch case rotates four methods over eight rounds. The JSON stores timing arrays by method (or spacing), then by round. Grid timings are divided by the repetition count.
- The C# harness checks the paired result against Direct4 on the grid. Maximum relative Frobenius error was 2.67 × 10⁻¹⁵. It also requires bitwise equality against the corresponding reference for the tiled variants, partial tiles, blocked direct products, stride probes and paired batch variants. The [Node checker](tile-check.cjs) checks coverage, timing values, reported grid errors and medians from 5,192 observations. It does not rerun the arithmetic.
- All timings are single-threaded Float64 on one laptop. The two passes reuse seeds. Background activity and CPU frequency were uncontrolled. These are measurements of a small paired identity and direct control kernels. They give no GPU or asymptotic performance estimate.
