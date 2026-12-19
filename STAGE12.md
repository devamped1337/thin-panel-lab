# Stage 12 · Compact plans, deeper splitting and GMP

[Implementation](exact12.c) · [Wrapper](exact12.py) · [Tests](stage12-test.py) · [Sweep](stage12-results.json) · [Paired trials](stage12-repeat.json) · [Audit](stage12-audit.json)

**Decision.** For repeated columns at 1,024 bits, try a compact one-split plan. For 4,096 bits test both depths. The two-split plan had the stronger median in the targeted reuse audit, while the one-split plan won more consistently. GMP generally won the corresponding one-use audit. No global default changed.

One split cuts stored matrix digits by **66.7%** versus Stage 11. It can also cost time. In the main sweep at side 256 and 1,024 bits, compact single-worker plans took 36.71 and 36.80 ms versus 28.34 and 32.83 ms for Stage 11. The second split was slower at that size. At side 200 and 4,096 bits the two-split plan improved from 235.49 ms with one worker to 65.34 ms with eight in the paired experiment, a 3.60× speedup. This machine exposes eight logical processors. Workers are software threads, with no pinning to physical cores.

## Matched comparisons with GNU MP 6.3.0

The [follow-up harness](stage12-repeat.py) used new seeds and sides. After the first sweep we chose one split at 1,024 bits and two splits at 4,096 bits. The two methods receive the same worker count, with sequential oneMKL inside each digit worker. All plans stay resident and get a zero-input warm-up. For each matrix, four fresh vector pairs are shared across worker counts, which rotate positions. Each pair of methods runs in ABBA first-position order over the four trials. Each answer is checked against Python integer dot products. Conversion of vectors and output is timed. Preparation and release are excluded.

**Speedup** is the median of four paired GMP time / compact time ratios. The compact method won all 36 comparisons in this set. They involve three matrices and twelve vector pairs, so these are correlated measurements.

| Side | Bits | Workers each | Speedup | Wins of 4 | Compact median ms |
|---:|---:|---:|---:|---:|---:|
| 200 | 1024 | 1 | 1.776 | 4 | 19.41 |
| 200 | 1024 | 4 | 1.646 | 4 | 8.38 |
| 200 | 1024 | 8 | 1.753 | 4 | 6.02 |
| 320 | 1024 | 1 | 1.646 | 4 | 67.55 |
| 320 | 1024 | 4 | 1.474 | 4 | 25.29 |
| 320 | 1024 | 8 | 1.507 | 4 | 21.2 |
| 200 | 4096 | 1 | 1.268 | 4 | 235.49 |
| 200 | 4096 | 4 | 1.221 | 4 | 85.12 |
| 200 | 4096 | 8 | 1.213 | 4 | 65.34 |

## Targeted audit of a loss

In the initial sweep the two-split plan lost to GMP at side 256, 4,096 bits, four workers on seed 124609. The [audit](stage12-audit.py) retested that configuration with six new matrices, one per permutation of the three methods. All received four workers and three identical input pairs per matrix. Every method must agree on all outputs, with the first pair also compared directly to Python. Reuse divides the medians of three calls. One use compares build plus first call plus release. Release was measured after call three. These measurements include pool startup on first use. Ratios above one favour the compact method.

| Splits | Comparison | Median GMP / compact | Wins of 6 | Range |
|---:|---|---:|---:|---:|
| 1 | Reuse | 1.121 | 6 | 1.039–1.236 |
| 2 | Reuse | 1.219 | 5 | 0.973–1.300 |
| 1 | One use | 0.912 | 2 | 0.693–1.295 |
| 2 | One use | 0.955 | 1 | 0.730–1.029 |

## Initial sweep

[Harness](stage12-bench.py) on Windows x64, Intel family 6 model 142, CPython 3.12.10, oneMKL 2026.3.0, Zig 0.14.1. Each cell is median apply time in milliseconds for three fresh vector pairs on one matrix. One plan at a time. Cases and method order reverse across seeds after rotation. Each method is checked against Python for the first pair and against the other methods for all three. The raw timing files also include setup and release. S11 is the original Stage 11 prepared one-split plan. G is a direct GMP mpz_addmul loop. D1 and D2 are compact plans with one and two splits. The number after × is the worker count.

| Side | Bits | Seed | S11 | G×1 | D1×1 | D2×1 | D2×2 | G×4 | D1×4 | D2×4 | D2×8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 1024 | 121280 | 7.85 | 13.60 | 8.61 | 10.72 | 7.15 | 6.22 | 4.45 | 4.90 | 4.83 |
| 256 | 1024 | 121536 | 28.34 | 60.53 | 36.71 | 38.50 | 22.84 | 22.89 | 14.75 | 16.12 | 13.46 |
| 256 | 2048 | 122560 | 115.12 | 183.40 | 120.10 | 133.84 | 68.14 | 114.51 | 47.67 | 45.79 | 34.05 |
| 256 | 4096 | 124608 | 477.98 | 504.55 | 427.91 | 428.21 | 250.82 | 209.14 | 156.25 | 142.39 | 121.71 |
| 256 | 4096 | 124609 | 398.88 | 610.57 | 497.79 | 381.00 | 244.56 | 178.13 | 149.18 | 189.01 | 112.79 |
| 256 | 2048 | 122561 | 110.48 | 169.29 | 122.00 | 108.19 | 62.02 | 61.84 | 43.86 | 41.72 | 32.92 |
| 256 | 1024 | 121537 | 32.83 | 69.92 | 36.80 | 54.66 | 28.45 | 24.33 | 16.42 | 18.68 | 33.67 |
| 128 | 1024 | 121281 | 9.05 | 15.80 | 9.59 | 11.63 | 7.42 | 7.18 | 4.28 | 5.45 | 5.35 |

This is a comparison with a particular compiled GMP loop, not a claim about all GMP algorithms, FLINT or record performance. The experiments share one machine with background activity, including a file search during earlier timings. No fixed clock, isolated cores or statistical independence is assumed. The audit ran after the search ended. Matrix digit storage is calculated from allocated array sizes, not peak process memory.

## Memory and exactness

[Stage 11](STAGE11.md) stores two halves and their difference as binary64 digits. The new plan stores just the original balanced digits as signed 32-bit integers in digit-major order. During a multiply each worker converts only its current matrix slice into a private double buffer. Workers process disjoint row ranges with sequential LP64 DGEMM. Right-panel digits are prepared once per call and shared. Each worker writes its own result rows. The GMP plan also partitions rows and has independent output accumulators, sharing read-only inputs.

Let the depth be $d=1$ or $2$, $b=2^d$, $B=2^r$, and $k=bt$. Matrix storage is $4kn^2$ bytes. At one split the digit count matches Stage 11, so this uses exactly one third of its $12kn^2$ bytes. At side 256 and 4,096 magnitude bits the Stage 11 plan has 218 digits and retains 163.5 MiB. The compact version uses 54.5 MiB at one split and 58 MiB at two (232 digits). The comparisons concern stored matrix arrays only. They exclude Python inputs, packing, oneMKL internal buffers and per-call scratch space.

The actual scratch arrays per call, summed over the row partitions, use at most $8n^2+32nt+32nk$ bytes for the expanded left slice, leaf output and accumulated integer coefficients. The shared right panel takes another $16nt\,3^d$ bytes. The worker count does not multiply the full matrix. Each worker gets a fraction of its rows.

For $w$ signed input bytes set $t=\lfloor8w/(br)\rfloor+1$. As in Stage 11, the guard bit allows balanced digits of magnitude at most $B/2$. Split both polynomials in half and apply the three-product identity recursively to the low, high and difference products. At two levels the nine leaves include the double difference $A_0-A_1-A_2+A_3$ (and the corresponding vector expression). A digit at a leaf has magnitude at most $2^{d-1}B$. The largest $r$ in 16 through 25 is selected subject to

$$
nt(2^{d-1}B)^2\le2^{53}.
$$

Thus conventional binary64 dot products, including the shifted partial sums, have integer terms and absolute sums within exact range. This assumes the same classical binary64 arithmetic as Stage 11. The worst-case double difference in the 32-bit expansion stays within $2^{26}$. After conversion to signed 64-bit, each leaf may contribute to at most four offsets per coefficient through the recursive identity. Even the loose bound $36\cdot2^{53}$ fits with room to carry. At $r\ge16$ the propagated carry shrinks fast enough to stay within that headroom. The output uses $\lfloor(2k+1)r/8\rfloor$ signed bytes. The finite checks verify the width and precision inequalities for every supported side, byte width and depth.

The test suite passed 525,312 layout checks, 652 exact output comparisons and 12 invalid-input checks. Cases include nonuniform row chunks, more workers than rows, concurrent calls on a shared plan, repeated applications, signed limits and coordinated extreme digit differences. The wrapper supports sides 1 through 512, magnitude bits 1 through 4,096, and one to eight workers. These are executable tests and a written argument, without formal verification.

## Reproduce

Use a fresh 64-bit Windows CPython 3.12 process. Install the project's pinned dependencies using `fetch-zig.py` and `fetch-mkl.py` if missing. The GMP control uses the native 64-bit-limb GNU MP 6.3.0 DLL from the Git for Windows UCRT64 distribution. The default path is `C:\Program Files\Git\ucrt64\bin\libgmp-10.dll`. Set `PANEL_GMP` to a trusted absolute path for an equivalent native x64 DLL. The benchmark uses a C loop calling mpz_addmul, with sign and limb conversion outside the scalar loop. No GMP binaries are distributed.

```powershell
python -B build11.py
python -B build12.py
python -B stage12-test.py
python -B stage12-bench.py stage12-results.json --report
python -B stage12-repeat.py stage12-repeat.json --report
python -B stage12-audit.py stage12-audit.json --report
```

Run each benchmark separately without arguments for fresh data. Existing timing files are protected from overwrite. Only summaries are printed. The raw files contain nanoseconds. Main and audit arrays store build, three applications and release, in that order.

```python
from exact12 import prepare
plan = prepare([[2, -1], [3, 4]], bits=1024, depth=1, workers=2)
try:
    assert plan([5, 6], [-2, 1]) == ([4, 39], [-5, -2])
finally:
    plan.close()
```
