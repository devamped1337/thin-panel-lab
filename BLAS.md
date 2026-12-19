# Eight columns against native OpenBLAS

**[Direct8](Direct8.cs) won all 144 cases when each call processed eight columns.** Its median speedup was 1.85× against the faster of two OpenBLAS builds in each case. When eight panels could be combined into a single 64-column product, OpenBLAS usually won, even after paying to join inputs and separate outputs.

This is a single-threaded Float64 comparison on one i5-8350U. Direct8 is a specialised direct FMA loop. The result does not establish a speedup for the paired identity, Strassen–Winograd, other processors, other BLAS implementations or general matrix multiplication.

## Main comparison

For each n, multiply the same dense n × n matrix by one, two or eight distinct n × 8 panels. Timings include the compute calls and output writes. For the first three rows everyone gets identical row-major input buffers and writes to the same preallocated output buffers. In the last two rows OpenBLAS gets a prejoined right matrix and writes a wide result. Direct8 continues to receive separate panels.

| Panels | OpenBLAS call shape | Direct8 wins | Median speedup of the leading method |
|---:|---|---:|---:|
| 1 | 1 × 8 columns | 48/48 | Direct8 1.85× |
| 2 | 2 × 8 columns | 48/48 | Direct8 1.84× |
| 8 | 8 × 8 columns | 48/48 | Direct8 1.85× |
| 2 | 1 × 16 columns | 46/48 | Direct8 1.29× |
| 8 | 1 × 64 columns | 8/48 | OpenBLAS 1.25× |

Each case is one size, seed and panel count. The comparison takes the faster OpenBLAS median separately for every case, giving BLAS the benefit of hindsight. Against each build alone, the median separate-call speedups were 1.855× for LP64 and 1.931× for ILP64. Both builds use double precision. The integer width refers to the BLAS dimensions and leading dimensions. The releases differ too, so this comparison cannot isolate the effect of integer width.

## Does it pay to combine panels?

A second experiment starts with separate inputs and finishes with separate outputs. It times copying each eight-column input into its position in the wide buffer, one DGEMM, then copying the result back out. Work buffers are preallocated. Direct8 processes each panel independently.

| Total columns | Direct8 wins with inputs already joined for BLAS | Direct8 wins with both copies timed | Median speedup including copies |
|---:|---:|---:|---:|
| 16 | 31/32 | 31/32 | Direct8 1.34× |
| 32 | 19/32 | 23/32 | Direct8 1.07× |
| 64 | 4/32 | 10/32 | OpenBLAS 1.13× |

Direct8 wins by matrix size with both copies timed, across four seeds per cell

| n | 16 columns | 32 columns | 64 columns |
|---:|---:|---:|---:|
| 64 | 4/4 | 4/4 | 4/4 |
| 128 | 4/4 | 4/4 | 4/4 |
| 256 | 4/4 | 4/4 | 0/4 |
| 504 | 4/4 | 4/4 | 1/4 |
| 512 | 3/4 | 4/4 | 1/4 |
| 1000 | 4/4 | 2/4 | 0/4 |
| 1024 | 4/4 | 1/4 | 0/4 |
| 1536 | 4/4 | 0/4 | 0/4 |

At 64 columns Direct8 kept all eight cases for n = 64 and 128. From n = 1,000 upward OpenBLAS took all twelve. Four seeds per size are too few to set a universal switch point. The main and copy trials use different seeds. Compare the two columns of wins in the second experiment to judge copy costs.

## Layout control

The LP64 control tries all eight choices of physically transposing A, B and C. Transposed output is computed as BᵀAᵀ. The benchmark prepares the layouts outside the timer and checks each logical result. Against the fastest layout selected independently for each case, Direct8 won 16/16 single-panel cases at a median 1.44× speedup. The layout control has two fresh seeds per size. This is a separate trial using a single build.

## Measurement and correctness

- [BlasMatch.cs](BlasMatch.cs) calls the native CBLAS DGEMM exports from the same .NET process that runs the public Direct8 function. There is no Python dispatch inside the timer. The two OpenBLAS builds both selected Haswell. The harness sets their thread count to one and checks it before and after timing. It uses alpha = 1 and beta = 0.
- The SciPy OpenBLAS package supplies OpenBLAS 0.3.34.481.6 (LP64). The NumPy 2.2.6 Windows wheel supplies OpenBLAS 0.3.29 (ILP64). [fetch-blas.py](fetch-blas.py) checks SHA-256 for each wheel and extracted DLL. The harness also checks both DLLs at load time. The repository contains no third-party binaries.
- Before each timed grid, six extra sizes (4, 12, 32, 68, 128 and 260) use integer entries from −7 through 7 and require exact agreement with scalar products. For floating inputs each output is filled with NaNs before checking. Every result must be finite and the maximum relative Frobenius error per panel against Direct8 must be below 10⁻¹¹. The largest recorded error was 1.39 × 10⁻¹⁵.
- Each method occupies every timing slot equally often in each direction. The harness warms up, chooses a common repetition count per case using Direct8 and records 18 rounds for the three-method or nine-method trials and 20 for five methods. Results are milliseconds per whole batch, divided by the repetitions. The summary takes the median of within-case ratios of median times. A win counts a case, not an individual timing.
- The two archives contain 24,384 method timings. The main study covers three passes, six seeds and eight sizes. The controls cover one layout pass and two conversion passes. A local file search overlapped the first main pass. The two subsequent passes also gave Direct8 every separate-call case. CPU frequency and background work were uncontrolled. No confidence interval or cross-machine claim is intended.
- The [checker](blas-check.cjs) verifies coverage, library IDs, configured threads, reported errors, sample counts and medians. It recomputes the comparisons from [main timings](blas-samples.json) and [control timings](blas-controls.json). The C# harness performs the numerical checks.

## Reproduce

Use Node.js to check the existing results. Fresh measurements use 64-bit Windows, AVX and FMA, Python 3 for the download, and PowerShell with .NET intrinsics. The recorded runs used PowerShell 7.7.0 and .NET 11.0.0. Run from this directory. The download script extracts only the two DLLs into the ignored blas-deps directory. No Python packages are installed.

```powershell
node blas-check.cjs
python fetch-blas.py
pwsh -NoProfile -File ./run-blas.ps1 -StartSeed 54031 -OutFile local-a.json
pwsh -NoProfile -File ./run-blas.ps1 -StartSeed 90864 -OutFile local-b.json
pwsh -NoProfile -File ./run-blas.ps1 -StartSeed 26783 -OutFile local-c.json
pwsh -NoProfile -File ./run-blas.ps1 -Layouts -StartSeed 72337 -OutFile local-layout.json
pwsh -NoProfile -File ./run-blas.ps1 -Conversions -StartSeed 45632 -OutFile local-copy1.json
pwsh -NoProfile -File ./run-blas.ps1 -Conversions -StartSeed 67381 -OutFile local-copy2.json
node blas-check.cjs local-a.json local-b.json local-c.json local-layout.json local-copy1.json local-copy2.json
```

The [runner](run-blas.ps1) refuses to overwrite output. Each invocation generates two seeds and reverses the size and batch order for the second. Running each trial in its own process keeps thread settings local to that trial.
