# Eight columns against Intel oneMKL

**Intel’s generated kernel won 83 of 84 comparisons against [Direct8](Direct8.cs) once the kernel was ready.** Its median speedup was 1.24×. Direct8 beat ordinary Intel DGEMM in 52 of the same 84 cases. Which Intel interface you compare against matters.

The three methods compute a dense row-major n × n matrix times an n × 8 panel in double precision, with one CPU thread. These measurements use an Intel Core i5-8350U on Windows, PowerShell 7.7.0, .NET 11.0.0 and Intel oneMKL 2026.3 (build 20261215). The earlier [OpenBLAS results](BLAS.md) are a separate experiment.

## When the kernel is ready

| Input pattern | Direct8 wins against ordinary DGEMM | Median DGEMM time / Direct8 time | Intel JIT wins against Direct8 | Median Direct8 time / JIT time |
|---|---:|---:|---:|---:|
| Repeat one matrix and panel | 20/48 | 0.943× | 48/48 | 1.352× |
| Cycle through distinct inputs | 32/36 | 1.168× | 35/36 | 1.155× |
| All sampled cases | 52/84 | 1.090× | 83/84 | 1.243× |

A ratio above one favours the method in the denominator. These are medians of within-case time ratios. Each win compares two medians for the same size, seed and input pattern.

Direct8 beat ordinary DGEMM in 17 of the 18 fixed-input cases at n = 1,000, 1,024 and 1,536. At n = 128, 256 and 504, ordinary DGEMM took all 18. The rotating trial cycles through enough distinct matrices to cover at least 24 MiB of matrix entries, with separate right panels and outputs. It starts at n = 256, so the two rows of the table cover different size ranges. There is no explicit cache flush.

The [harness](MklMatch.cs) calls Intel’s ordinary cblas_dgemm and its dimension-specific just-in-time (JIT) interface. It requests a row-major kernel for n × 8 × n with alpha = 1 and beta = 0. All 84 recorded requests returned MKL_JIT_SUCCESS. The ordinary library may use its own internal optimisations. This comparison measures the public interfaces. The JIT timer here excludes creation, pointer lookup and destruction.

## Charging Intel for setup

In a separate trial each batch uses a fixed matrix and a sequence of distinct eight-column panels. One timed JIT batch creates the kernel, retrieves the function pointer, runs every multiply and destroys the kernel. The alternatives call Direct8 or DGEMM for each panel. All inputs and outputs are preallocated. Library loading and process startup are excluded, and each shape is warmed up before timing.

Each cell counts which method was fastest across four seeds, in the order **Direct8 / DGEMM / Intel JIT**. A dash means the batch size was not tested.

| n | 1 panel | 2 panels | 8 panels | 32 panels | 128 panels |
|---:|---:|---:|---:|---:|---:|
| 64 | 0 / 4 / 0 | — | 3 / 1 / 0 | 0 / 4 / 0 | 0 / 1 / 3 |
| 128 | 0 / 4 / 0 | — | 0 / 4 / 0 | 0 / 4 / 0 | 0 / 2 / 2 |
| 256 | 2 / 2 / 0 | — | 0 / 4 / 0 | 0 / 1 / 3 | — |
| 504 | 0 / 4 / 0 | — | 0 / 3 / 1 | 0 / 1 / 3 | — |
| 512 | 0 / 4 / 0 | — | 0 / 3 / 1 | 0 / 1 / 3 | — |
| 1000 | 2 / 0 / 2 | 1 / 0 / 3 | 1 / 0 / 3 | — | — |
| 1024 | 2 / 0 / 2 | 1 / 0 / 3 | 0 / 0 / 4 | — | — |
| 1536 | 0 / 0 / 4 | 2 / 0 / 2 | 0 / 0 / 4 | — | — |

At n = 128, ordinary DGEMM won all four trials even at 32 panels. At n = 1,024, the single-panel result split evenly between Direct8 and Intel JIT, then Intel JIT took all four eight-panel trials. The small number of seeds and occasional reversals make a precise break-even count unreliable. For a stable repeated shape, benchmark a reusable Intel kernel. For a one-off job, include setup and compare against ordinary DGEMM as well.

## Reproduction and checks

The [timing archive](mkl-samples.json) contains three runs with the same seeds and fixed-input sizes as the earlier OpenBLAS grid. The [setup archive](mkl-lifetime.json) contains two more runs. A pass uses the starting seed and that seed plus 101, reversing size and trial order on the second seed. Each method occupies every timing slot equally often in both directions. Each case uses the same repetition count for all three methods. Timings are milliseconds per product in the first archive and milliseconds per complete batch in the second.

The harness requires the sequential LP64 interface and checks Intel’s reported maximum thread count before and after timing. For each seed it compares six small integer examples with scalar products. Before timing it fills outputs with NaNs and checks every panel against Direct8. The largest relative Frobenius error observed was 1.385 × 10⁻¹⁵. Background activity and clock speed were uncontrolled. These results do not address multithreaded performance, GPUs or platforms beyond this laptop.

Use Node.js to verify the two saved archives. The [checker](mkl-check.cjs) recomputes medians and comparisons from 8,280 method timings and checks coverage, thread settings, JIT status in the first archive and reported errors. The C# harness performs the numerical tests and rejects a JIT fallback in the setup trial.

Fresh measurements require 64-bit Windows with AVX2 and FMA. The [download script](fetch-mkl.py) verifies the pinned 183 MB PyPI wheel and five DLLs, extracting the sequential AVX2 subset under the ignored blas-deps/mkl directory. It installs nothing globally. Use a fresh PowerShell process per pass. Choose new output filenames on subsequent runs.

```powershell
node mkl-check.cjs
python fetch-mkl.py
pwsh -NoProfile -File ./run-mkl.ps1 -StartSeed 54031 -OutFile intel-a.json
pwsh -NoProfile -File ./run-mkl.ps1 -StartSeed 90864 -OutFile intel-b.json
pwsh -NoProfile -File ./run-mkl.ps1 -StartSeed 26783 -OutFile intel-c.json
pwsh -NoProfile -File ./run-mkl.ps1 -Lifetime -StartSeed 45632 -OutFile intel-d.json
pwsh -NoProfile -File ./run-mkl.ps1 -Lifetime -StartSeed 67381 -OutFile intel-e.json
node mkl-check.cjs intel-a.json intel-b.json intel-c.json intel-d.json intel-e.json
```
