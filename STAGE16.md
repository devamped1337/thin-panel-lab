# Stage 16 · Shorter digit convolutions and compact limb products

[Selector](select16.py) · [C kernels](exact16.c) · [Correctness checks](stage16-test.py) · [Stage 15](STAGE15.md)

**Decision** — Stage 16 removed the measured full-width regression in this sample. It also won eight of eight warm calls on 4,096-bit mixed inputs against the four-process FLINT control. Keep the new path opt-in. The fastest method for a cold single call or a native parallel caller is unresolved.

## Three uses from Python

[Trial](stage16-bench.py) · [Raw nanoseconds](stage16-results.json)

A, B and C refer to Stage 13, Stage 15 and Stage 16 respectively. The clock includes selection, setup, three calls returning Python integers, close and plan disposal. Output comparison and input generation are outside the clock. Adaptive plans pack lazily, so compare **totals** across versions. Processes and module imports were warm. Each batch used a new signed matrix and three changing pairs. All three stages got the same inputs and every output was checked against direct Python integer dot products.

Every primary case has six independently seeded matrices and every order of the three methods occurs once. Secondary cases use just two seeds in opposite orders. The [Stage 15 generator](stage15-bench.py) shuffles each row and vector independently. Full means every entry has the advertised magnitude width. Mixed means ceil(n/16) entries at that width and the rest exactly 32 bits. The other two fractions replace 1/16 with 1/4 or 1/2. All entries are nonzero. These shapes informed tuning. The measurements use fresh seeds.

Times are separate medians in milliseconds. Each ratio is the median of the paired earlier time divided by the Stage 16 time, with Stage 16 wins in parentheses. Above one favours Stage 16.

| Side | Bits | Matrix / vectors | Path | A ms | B ms | C ms | A/C | B/C |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / mixed | L4 | 30.65 | 8.44 | 8.36 | 3.805 (6/6) | 1.060 (4/6) |
| 200 | 1024 | Full / full | D14 | 34.04 | 36.45 | 31.46 | 1.061 (6/6) | 1.128 (6/6) |
| 256 | 4096 | Mixed / mixed | L4 | 426.77 | 29.42 | 21.18 | 19.757 (6/6) | 1.273 (6/6) |
| 256 | 4096 | Full / full | D14 | 475.29 | 468.95 | 379.24 | 1.235 (6/6) | 1.225 (6/6) |
| 200 | 1024 | Mixed / full | M4 | 34.80 | 14.51 | 15.21 | 2.279 (2/2) | 0.948 (1/2) |
| 200 | 1024 | Full / mixed | M4 | 35.27 | 19.31 | 19.47 | 1.820 (2/2) | 0.997 (1/2) |
| 256 | 4096 | Mixed / full | M4 | 420.54 | 64.80 | 63.75 | 6.679 (2/2) | 1.020 (1/2) |
| 256 | 4096 | Full / mixed | M4 | 437.45 | 98.65 | 100.38 | 4.352 (2/2) | 0.985 (1/2) |
| 160 | 1536 | Quarter / quarter | M4 | 41.66 | 13.73 | 13.92 | 3.001 (2/2) | 0.987 (1/2) |
| 160 | 1536 | Half / half | M4 | 42.66 | 23.06 | 22.56 | 1.885 (2/2) | 1.021 (2/2) |

C won 36/36 batches versus A and 29/36 versus B. All 12 full-width comparisons favoured C over both. The seven losses to B include two of six at 200 mixed and five of the 12 secondary cases. In particular the one-sided cases split 4/8. The roughly 6% gain versus A at 200 full warrants replication. Gains at 256 full were larger, with median time per call after the first of 109.73 ms for C versus 138.75 ms for A and 134.45 ms for B.

**Startup outlier** — The first 200 mixed Stage 16 pilot took 10,099 ms through the first result, including preparation. It used seed 160200 before the final tuning changes. I could not reproduce or isolate the delay. Three separate [fresh-process probes](stage16-cold.py) of that seed after tuning measured 11.28–12.65 ms setup and 14.78–15.76 ms first application after imports and data generation. These probes do not recreate the original process history. The main table uses a separate warmed protocol and fresh seeds.

## Warm calls against explicitly parallel FLINT

[Harness](stage16-parallel.py) · [Raw nanoseconds](stage16-parallel.json)

The [Stage 14 workers](stage14-race.py) each hold one quarter of the rows, with one FLINT thread in each of four persistent processes. One warm-up and four measured pairs per matrix, two new matrices per case, ABBA order for which method starts. Both sides take Python columns to Python integer lists, excluding matrix setup and process launch. B in this separate file denotes Stage 16. P includes communication and conversion. Pmax is the longest child multiply, excluding those costs and ignoring staggered starts. It is a diagnostic, not a timed in-process parallel implementation.

| Side | Bits | Input | Stage 16 ms | P ms | Pmax ms | Median paired P / Stage 16 | Wins |
|---:|---:|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Full | 6.532 | 12.846 | 9.924 | 1.962 | 8/8 |
| 256 | 4096 | Full | 93.673 | 154.290 | 145.166 | 1.614 | 8/8 |
| 200 | 1024 | Mixed | 1.246 | 2.241 | 0.466 | 1.731 | 8/8 |
| 256 | 4096 | Mixed | 4.064 | 5.675 | 1.844 | 1.409 | 8/8 |

Both mixed Pmax medians are substantially below Stage 16. A lower-overhead FLINT interface could reverse those results. These 32 pairs share just eight matrices. The Stage 15 parallel study used different seeds, so compare stages directly using the matched three-use table.

## What changed

* Stage 16 snapshots and counts exact built-in integers in a single pass over each set of tuple rows. The first digit conversion uses those same pinned pointers. It skips the second Stage 13 matrix snapshot and reuses a worker pool across changes of route. It still scans the panel on each call.
* D uses the calibrated split depth and larger balanced digits with periodic transfers into signed 64-bit storage. For sides up to 256 the radix exponents are 22 at depth one and 21 at depth two. Larger sides use 21 and 20. The final digit count is rounded up to a multiple of the block count with a sign guard. At side 256 and 4,096 bits, depth one shrinks from 109 to 94 digits per half. Each leaf now computes 94² rather than 109² digit pairings, a 25.63% reduction before accounting for transfers. This is a local implementation change, independent of the Stage 9 bilinear count.
* For short operands L accumulates one-limb pairs directly, then uses GMP's low-level addmul, multiply and add functions for longer pairs. V uses the portable inner loop when those symbols are absent or GMP is disabled. M reuses Stage 15's compact read-only GMP descriptors with Stage 12 addmul for intermediate work. No externally allocated descriptor is ever cleared by GMP.
* As in Stage 15 the work estimate multiplies mean limb lengths and divides by the square of the advertised capacity. It ignores alignment of the heavy matrix columns with heavy vector entries. At capacity ≥16 limbs, M is preferred between 4% and one third of nominal work if GMP is available. Very light cases use L or V. Above one fifth without GMP the digit path is used. A calibrated GMP choice can also use M. A plan can retain both matrix representations until close.

## Bounds and checks

Let r denote the exponent of B = 2ʳ and let t be digits per block. On a leaf with h differences the digit magnitude is bounded by 2^(r−1+h). A GEMM update adds n products per slot. The C loop clears the active output band after at most floor(2^(53−2(r−1+h))/n) updates. This is at least one in every supported layout. Each addition within that interval, including a previous GEMM output, has absolute term sum at most 2⁵³. This requires classical binary64 accumulation with unit scales. The drain covers exactly the union of updated slots, including overlapping convolution coefficients. Subsequent bands add their contributions in integer storage.

For one split, low and high each have at most two placements, while the difference has one placement with four times the product bound. Thus the sum of absolute placement weights is at most 2+2+4 = 8 per depth. Even counting every partial drain, each final coefficient has absolute term sum at most n·t·2^(2r−2)·8^depth because each placement receives at most t updates in total. This is below 2⁶⁰ over the supported grid. One further such bound suffices for the incoming carry by induction. The signed output width is checked against the full rounded byte domain.

L and V keep separate nonnegative sums. A one-limb product plus the first destination limb fits unsigned 128 bits. The high part plus the second limb needs at most 65 bits. Propagating the remaining carry cannot exceed the allocated stride since each partial sum is below 512·2^(128L) for at most L input limbs and each slot has 2L+1 limbs. The longer pair scratch product needs at most 2L limbs. M uses the previous bound for signed export.

The [native tests](stage16-test.py) matched Python on 32,254 scalar outputs. They cover all 513 signed storage widths, aligned large differences at both depths, radix changes at 256/257, correlated long operands, carry chains, mutation, missing GMP and missing adapter fallback. The bound sweep visits 525,312 side/width/depth combinations. The original Stage 15 and 13 suites passed again. This does not formally verify the compiler, BLAS or GMP.

## Reproduction

Stock Windows x64 CPython 3.12.10, Intel family 6 model 142, Zig 0.14.1, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Start from the [Stage 15 dependencies](STAGE15.md). The two reports can be replayed without native builds. Use new filenames when retiming.

```powershell
python -B stage16-bench.py stage16-results.json --report
python -B stage16-parallel.py stage16-parallel.json --report
python -B build16.py
python -B stage16-test.py
python -B stage16-cold.py
python -B stage16-bench.py local-16.json
python -B stage16-parallel.py local-16-parallel.json
```

```python
import select16
name, plan = select16.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    first, second = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

Use serial calls on each plan. The private CPython 3.12 layout and Windows DLL assumptions remain. A missing Stage 16 DLL or unsupported Stage 13 adapter selects the previous Stage 13 interface. These are single-machine exploratory results without controlled clocks, CPU pinning or measured peak memory. Existing defaults, calibration data and earlier kernels are unchanged.
