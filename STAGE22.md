# Stage 22 · Smaller six-way matrix cache

**Stage 22 won 31 of 32 full batches against Stage 21, with a paired median speedup of 1.204×.** The cache uses 26.5–27.0% fewer bytes across these shapes. Its measured construction took about 31% less time on the paired median (1.455×). Setup plus call one improved by 1.273×. Repeat calls won 53 of 64 against Stage 21 with a median ratio of 1.104×. Against Stage 20 the repeat ratio was 1.641× with all 64 comparisons in favour of Stage 22.

These are fresh, fully dense inputs with three uses per plan. Single-use plans still go through Stage 20. At sides 192 and 257 the paired median for setup plus the first call remained slightly slower than Stage 20. The new path is opt-in. All earlier selectors remain unchanged.

## Matrix footprint and construction

Cache sizes refer to the actual matrix buffer, checked against the layout formula. Build time measures the first matrix worker task in milliseconds. Size 512 is a memory and correctness diagnostic only. All ratios divide Stage 21 time by Stage 22 time. Parentheses count Stage 22 wins.

| Side | Bits | 21 MiB | 22 MiB | Saved | 21 build ms | 22 build ms | Build ratio |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 192 | 3072 | 37.13 | 27.11 | 27.0% | 28.89 | 21.20 | 1.377 (7/8) |
| 256 | 4096 | 85.25 | 62.625 | 26.5% | 64.60 | 46.00 | 1.455 (8/8) |
| 320 | 4096 | 133.20 | 97.85 | 26.5% | 98.78 | 69.65 | 1.418 (8/8) |
| 257 | 3584 | 77.60 | 56.88 | 26.7% | 59.90 | 39.71 | 1.511 (8/8) |
| 512 | 4096 | 341.00 | 250.50 | 26.5% | — | — | — |

The [separate process samples](stage22-memory.json) also showed lower Windows peak working sets. Each row is one fresh process per version with matching input data. A working set includes the interpreter, libraries, inputs and other allocations. Its peak can vary between processes. The measured difference should not be treated as a universal memory guarantee.

| Side | Stage 21 peak MiB | Stage 22 peak MiB | Saved MiB |
|---:|---:|---:|---:|
| 256 | 152.57 | 130.43 | 22.14 |
| 512 | 532.86 | 441.65 | 91.20 |

## Full timings and losses

The figures are median milliseconds. Batch includes plan construction, three calls, output conversion and release. Start includes plan construction and call one. Later pools the second and third calls, each paired by seed and call index. The reported speedups are medians of individual baseline/Stage 22 ratios. Above one favours Stage 22. Ratios of displayed medians can differ from paired ratios. The pooled figure gives equal weight to each shape by trial count.

| Side | Phase | 21 ms | 20 ms | FLINT ms | 22 ms | 21/22 | 20/22 | FLINT/22 |
|---:|:---|---:|---:|---:|---:|---:|---:|---:|
| 192 | Batch | 97.89 | 99.14 | 151.60 | 81.12 | 1.212 (7/8) | 1.202 (7/8) | 1.828 (8/8) |
| 192 | Start | 50.50 | 39.62 | 61.31 | 40.69 | 1.244 (7/8) | 0.987 (4/8) | 1.549 (7/8) |
| 192 | Later | 19.83 | 26.43 | 44.56 | 17.23 | 1.139 (14/16) | 1.573 (16/16) | 2.563 (16/16) |
| 256 | Batch | 232.01 | 257.18 | 403.37 | 193.59 | 1.200 (8/8) | 1.328 (8/8) | 2.103 (8/8) |
| 256 | Start | 114.64 | 100.35 | 159.39 | 91.94 | 1.243 (8/8) | 1.095 (7/8) | 1.759 (8/8) |
| 256 | Later | 48.41 | 73.72 | 125.73 | 43.67 | 1.061 (12/16) | 1.685 (16/16) | 2.864 (16/16) |
| 320 | Batch | 351.86 | 427.36 | 630.62 | 294.32 | 1.193 (8/8) | 1.470 (8/8) | 2.182 (8/8) |
| 320 | Start | 176.72 | 170.97 | 260.73 | 140.38 | 1.274 (8/8) | 1.211 (8/8) | 1.794 (8/8) |
| 320 | Later | 71.61 | 122.55 | 186.07 | 66.86 | 1.082 (14/16) | 1.826 (16/16) | 2.800 (16/16) |
| 257 | Batch | 201.70 | 204.33 | 322.32 | 164.82 | 1.224 (8/8) | 1.237 (8/8) | 1.978 (8/8) |
| 257 | Start | 102.70 | 80.07 | 133.45 | 81.91 | 1.319 (8/8) | 0.979 (3/8) | 1.628 (8/8) |
| 257 | Later | 40.79 | 57.37 | 96.25 | 35.44 | 1.161 (13/16) | 1.539 (16/16) | 2.731 (16/16) |

The one batch loss against Stage 21 occurred at side 192, seed 221000. Stage 22 took 139.35 ms versus 92.83 ms. Its matrix build took 73.83 ms versus 24.13 ms. The measured build difference exceeds the whole-batch loss. The cause of that slow build is unknown. No trials were discarded. Stage 22 lost 11 individual repeat comparisons to Stage 21. It won 31/32 batches against Stage 20 (1.309×) and 32/32 against the native FLINT comparison (1.992×). The FLINT result applies to this particular integration and host.

## Storage and calculation

[select22.py](select22.py) retains [Stage 21's six-way Toom calculation](STAGE21.md), including its exact inverse table and final division by 1,008,000. Stage 20 still gets the first chance to reduce structured columns. The new [native code](exact22.c) targets dense products with n ≥ 192, at least 3072 declared bits and more than one planned use. It falls back through Stage 21 when the new DLL is unavailable or only one use is declared.

Let w = floor((bits + 8)/8), t = floor(8w/138) + 1 and B = 2²³. Stage 21 keeps 11(t+1) signed 32-bit planes for each matrix entry. Each of the eleven evaluation points contributes t balanced digits followed by one carry. The new representation uses the same numeric digits.

* **Balanced digits.** Each digit lies between −2²² and 2²²−1. Its low 24 bits therefore determine its signed value. For each group of 32 entries the packer places four groups of eight digits into eight parallel 96-bit words. Lane i holds digits i, i+8, i+16 and i+24 of the group, in that order. Three unaligned 256-bit stores write the words. The decoder reverses these shifts and sign-extends the digits before converting exactly to binary64. A partial group uses consecutive signed little-endian triples.
* **Carry planes.** Zero and infinity select the two end blocks and have zero carry. At the next six points the absolute weight sum is at most 63. With a prior carry bounded by 32, rounding the new digit to base B gives another carry of magnitude at most 32. These six planes need one signed byte apiece. At the final three points the absolute weight sum is 364. The carry magnitude stays at most 182, which requires two signed bytes. These bounds follow by applying floor((v+B/2)/B) to both signed extremes of the weighted sum plus the prior carry.
* **Worker layout.** A worker owns all the planes for its consecutive row range. The packed byte count per entry is 33t + 6 + 6 = 33t + 12, compared with 44(t+1). Each worker starts at its first entry index times that byte count. Groups restart at each plane. The 256-entry conversion chunks cannot split a complete group. The plan rejects a changed worker count before reusing a cache.
* **Conversion.** Eight independently signed CPython magnitudes are transposed in scratch space and decoded together. Each 23-bit window needs at most two adjacent 30-bit digits. The last read is zero-padded, and the decoder checks for excess digits and unconsumed carries. Up to seven leftover inputs use the original scalar conversion. Matrix evaluations are packed only after their ordinary balanced carries have been applied.
* **Multiplication.** The two implicit zero planes skip one GEMM apiece. At 4096 bits each worker issues 339 calls instead of 341. The scalar digit-pair count including zero planes would be 10,571. Removing two left planes of 31 pairings leaves 10,509 issued pairings. The main change is in memory traffic and conversion, with no claim of a new asymptotic multiplication algorithm. Each dot still obeys the Stage 21 absolute bound 512 × 2⁴⁴ = 2⁵³. Ordinary full-precision binary64 BLAS, the supported CPython integer layout and the project's Windows x64 ABI remain assumptions.

## Measurement protocol

The [timing harness](stage22-bench.py) uses [the existing generator](stage15-bench.py) with independent signs, the top magnitude bit set and uniform remaining bits. All shapes have been studied before. Each shape has eight fresh matrices. The same matrix and three fresh vector pairs go to each of the four methods. Two balanced sets of four orders put each method in each position twice. Each ordered pair of neighbouring methods appears twice. Input construction, garbage collection before each plan and the Python reference calculations are outside the timer. One untimed trial warms all four methods. The preceding pilots are excluded.

* A is Stage 21, the unpacked six-way implementation.
* B is Stage 20, which takes the Stage 19 three-way route on this grid.
* C is [native FLINT](flint17.py), four independent row blocks in one process with one internal thread each.
* D is Stage 22 with packed six-way evaluations.

All methods have a four-worker cap. Stage 20, 21 and 22 use the same lightweight timing wrapper around the first worker task. This measures matrix conversion and packing, including thread pool creation and first writes to the mapping. It excludes the earlier snapshot and mapping reservation. These costs are included in start and batch. Build time is nested in the first call and must not be added again. The two cache fields for FLINT are zero placeholders because this instrumentation does not observe FLINT's allocation or construction. Its full setup, calls, output conversion and release are timed.

[Raw timing records](stage22-results.json) include nanoseconds for all five phases, the build interval and the byte size of each observed ctypes cache. The byte counts exclude the Python integers and references, compact representation, mapping overhead, worker scratch and panel. The [separate memory script](stage22-memory.py) runs each plan in a fresh process with the same matrix and vectors within a shape. Both builds are loaded as Python modules. The chosen adapter, interpolation table and oneMKL are warmed before input generation. Windows working set is sampled before plan creation and after the first result with the plan still open. The peak includes the entire process lifetime up to that second sample. Python reference sums run afterwards. Those separate processes are excluded from timing.

This is one Windows x64 machine with Intel family 6 model 142, CPython 3.12.10, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Affinity, clocks and paging were uncontrolled. The measurements do not identify the independent contribution of each code change. The repeated calls share a matrix and are correlated. This does not establish a win for every CPU, worker count, input distribution or FLINT configuration.

## Checks and reproduction

All 196,800 scalar outputs from the timing grid matched direct Python integer sums. The four separate memory processes checked another 3,072 scalar outputs against Python. The [Stage 22 suite](stage22-test.py) independently decoded 85,371 cached point values across the 129 eligible signed byte widths. It covered scalar tails, unaligned slice boundaries with guard bytes, chunk boundaries, signed limits and carries too large for a signed byte. It passed 9,222 end-to-end scalar comparisons including one and four workers, a dot reaching 2⁵³, reduced and constant inputs, mutation, rejected values, plan closure and fallback. The [Stage 21 regression suite](stage21-test.py) passed 56,760 evaluation checks and 9,222 scalar comparisons. These finite tests depend on the same ABI and full-precision BLAS assumptions as Stage 21.

Start with the [Stage 21 prerequisites](STAGE21.md), including the Zig 0.14.1 compiler and an AVX2 Windows x64 host. The timings require the pinned FLINT wheel. Replay only needs the checked-in scripts, data and standard Python. Each measurement command requires a fresh output filename.

```powershell
python -B build22.py
python -B stage22-test.py
python -B stage21-test.py
python -B stage22-bench.py stage22-results.json --report
python -B stage22-memory.py stage22-memory.json --report
python -B stage22-bench.py local-main22.json
python -B stage22-memory.py local-memory22.json
```

```python
import select22
name, plan = select22.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    for x, y in pairs:
        left, right = plan(x, y)
        print(getattr(plan, "last", name))
finally:
    plan.close()
```

Make calls serially on a given plan. P6x23-4 identifies the four-worker packed route. Use the expected reuse count when preparing the plan. Omitting it keeps the single-use behaviour.
