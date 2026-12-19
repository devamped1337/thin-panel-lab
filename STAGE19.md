# Stage 19 · Wider dense digits and one interpolation pass per point

On fresh full-width random inputs the [Stage 19 plan](select19.py) won **21 of 24** three-call batches against the Stage 18 default, **15 of 24** against Stage 18's experimental Toom-20 and **24 of 24** against the native FLINT comparison. All 147,456 timed scalar outputs matched independent Python sums.

The clearest improvement was side 256 with 4096-bit entries. Stage 19 beat the default in eight of eight batches and 16 of 16 later calls, with paired median speedups of 1.146× and 1.170×. Against Toom-20 the batch speedup was only 1.052× there. At side 320 that comparison split four wins each and the paired ratio fell to 0.997×. The separate aligned-digit trial also erased the clear advantage over both Stage 18 routes. Keep Stage 19 opt-in.

## Timings

Times are medians in milliseconds. Ratios above one favour Stage 19. Parentheses count Stage 19 wins. The first shape uses 3072-bit entries, the other two use 4096. Start includes setup and the first call. Later uses calls two and three.

| Side | Phase | 18 ms | Toom-20 ms | FLINT ms | 19 ms | 18/19 | Toom-20/19 | FLINT/19 |
|---:|:---|---:|---:|---:|---:|---:|---:|---:|
| 192 | Batch | 151.961 | 144.387 | 211.538 | 134.852 | 1.135 (7/8) | 1.056 (6/8) | 1.557 (8/8) |
| 192 | Start | 63.992 | 57.497 | 89.522 | 53.653 | 1.182 (7/8) | 1.097 (6/8) | 1.622 (8/8) |
| 192 | Later | 41.970 | 42.000 | 63.987 | 36.322 | 1.125 (12/16) | 1.095 (14/16) | 1.694 (16/16) |
| 256 | Batch | 430.453 | 398.405 | 622.425 | 369.486 | 1.146 (8/8) | 1.052 (5/8) | 1.580 (8/8) |
| 256 | Start | 171.274 | 151.253 | 246.409 | 138.637 | 1.193 (8/8) | 1.079 (6/8) | 1.624 (8/8) |
| 256 | Later | 125.951 | 119.923 | 182.045 | 107.319 | 1.170 (16/16) | 1.047 (13/16) | 1.653 (16/16) |
| 320 | Batch | 722.076 | 619.322 | 890.167 | 649.339 | 1.132 (6/8) | 0.997 (4/8) | 1.401 (8/8) |
| 320 | Start | 272.296 | 236.387 | 361.984 | 237.036 | 1.152 (6/8) | 1.032 (5/8) | 1.469 (8/8) |
| 320 | Later | 209.880 | 194.200 | 268.577 | 189.768 | 1.137 (13/16) | 1.052 (9/16) | 1.501 (16/16) |

### Aligned-digit stress case

The [stress run](stage19-stress.py) has [separate records](stage19-stress.json). It uses four fresh seeds, side 256, nominal width 4096 and the same four method orders once each. The inputs have 186 nearly maximal negative radix-2²² digits with random low 128 bits, and eight distinct matrix rows repeated across the side. This deliberately changes the distribution and locality. Treat it as a diagnostic only. All 24,576 timed scalar outputs matched Python.

Every one of the twelve vector pairs produced partition counts (1, 1, 2, 1, 7), giving 756 GEMM calls per worker. Median batch times were 454.230 ms for the Stage 18 default, 415.866 ms for Toom-20, 635.328 ms for FLINT and 413.553 ms for Stage 19. Paired ratios were 1.021× (2/4), 0.999× (2/4) and 1.537× (4/4) respectively. In the second trial Stage 19 took 497.040 ms against Toom-20's 402.923 ms. There is no guarantee that the smaller digit count wins on structured data.

## What changed

This is a separate [opt-in selector](select19.py) on top of Stage 18. Only products routed to dense calculation with side at least 192 and declared bits at least 3072 use T22. Compact inputs, smaller dense cases and missing-adapter fallback use the existing routes. The earlier selectors, including the Stage 18 default, are unchanged.

* The [native kernel](exact19.c) keeps the five Stage 18 evaluation points and the same polynomial interpolation. The radix grows from 2²⁰ to 2²². A specialised converter takes eleven 30-bit CPython digits at a time into fifteen balanced digits, followed by a tail. Workers fill an anonymous mapping directly. The ctypes view keeps the mapping alive until the plan releases the matrix.
* A scan of the two evaluated right-hand sides sets safe boundaries along the inner dimension. All workers use those same boundaries. Each GEMM overwrites a small output tile. Exact integer additions combine the partial dots into the appropriate convolution band. Interpolation runs once per evaluation point, regardless of the number of pieces. Stage 18 repeatedly applied the interpolation weights on draining a floating-point band.
* Early pilots stacking successive planes as extra rows or joining them along the inner dimension with shifted, padded vectors did not reliably improve timings. Both grew temporary buffers. Those variants were dropped before the matched run. The final measurements combine the layout, conversion, accumulation and reconstruction changes. They cannot isolate the benefit of each change.

### Work and storage

Here t denotes digits per block. There are three blocks. The per-scalar digit-pair count is 5t² for both Toom implementations. A partition splits an inner product without repeating its terms. These counts exclude conversion, additions, panel scans, reconstruction and call overhead. Matrix storage below only counts the cached 32-bit planes, excluding the original Python integers, pointers, scratch and any compact representation.

| Side | Bits | Stage 18 Toom t → Stage 19 t | Digit pairs | Stored matrix MiB |
|---:|---:|:---|:---|:---|
| 192 | 3072 | 52 → 47 | 13520 → 11045 | 21.94 → 19.83 |
| 256 | 4096 | 69 → 63 | 23805 → 19845 | 51.75 → 47.25 |
| 320 | 4096 | 69 → 63 | 23805 → 19845 | 80.86 → 73.83 |

At 4096 bits that removes 16.6% of the digit products and 8.7% of the cached matrix bytes versus Stage 18 Toom. It does **not** imply a proportional time saving. Each worker makes t times the sum of the five partition counts in GEMM calls. Values with large absolute column sums require more calls. The new code also adds an integer band, so the matrix reduction is not a peak memory measurement. This is an implementation of standard Toom-Cook multiplication with data-dependent splitting, with no claim of new asymptotic bounds.

### Why the arithmetic is exact under the stated assumptions

1. Inputs are signed w-byte values with w = floor((bits + 8)/8). Let t = floor(8w/66) + 1 and k = 3t ≤ 189. Since 66t exceeds 8w by at least two bits, the balanced conversion has a guard for signed carry. Each digit has magnitude ≤ 2²¹. The Stage 16 scanner checks size and type before workers read the pinned immutable objects.
2. At points 0, infinity, 1, −1 and 2, the absolute row sums a of the Stage 18 evaluation map are 1, 1, 3, 3 and 7. Each left operand at a point has magnitude ≤ a × 2²¹. The right panel scan greedily extends an interval while **every** column's sum of absolute values stays ≤ floor(2³²/a). Thus even the sum of absolute products in one dot is ≤ 2⁵³. This assumes standard binary64 dot products with exact integer inputs, ordinary addition and multiplication or FMA, and no reduced precision or transformed multiplication. The bound is independent of summation order. Each nonfinal piece contains at least floor(2048/a²) rows, at least 41 at the largest norm. Even n = 512 needs at most 13 pieces per point. There is space for 16 endpoints.
3. Each partial result converts exactly to a signed integer. The band and scaled interpolation use unsigned arithmetic modulo 2⁶⁴. Intermediate weighted combinations may wrap. The Stage 18 coefficient identity gives exactly six times the desired convolution after cancellation. Its absolute value at any final coefficient is bounded by 6 × 512 × 189 × 2⁴² < 2⁶², so the signed two's-complement representative is unambiguous. The kernel rejects any coefficient not divisible by six. After division the carry recurrence is bounded by the coefficient bound divided by six times the geometric sum 1/(1−2⁻²²), well inside signed 64 bits. The output width floor((2k+1)22/8) bytes suffices for the signed sum of 512 products at every supported width.
4. The build assumes the project's Windows x64 two's-complement casts, arithmetic right shift, stock 64-bit CPython 3.12 layout and sequential oneMKL. Neither a divisibility check nor the test suite proves correctness on other BLAS implementations or ABIs.

## Measurement protocol

[Raw nanoseconds](stage19-results.json) and [replay code](stage19-bench.py) cover 24 independent matrices with three new pairs of vectors apiece. Entries are random signed integers with the advertised magnitude bit length. The [existing generator](stage15-bench.py) computes Python integer dot products outside the timer. All methods use the same inputs and are checked against those sums after timing. One untimed dense trial warms all four implementations.

* A is the Stage 18 default, including the large dense guard.
* B is Stage 18 with `toom=True`.
* C is the [native FLINT 3.6.0 comparison](flint17.py) with four independent row blocks in one process and one internal thread per block.
* D is the Stage 19 selector. It does not require FLINT to run.

Each shape has two balanced sets of four orders. Each method occurs twice in every position, and every ordered pair of distinct neighbours occurs twice. The timings include Python output conversion. Batch includes setup, all three calls and release. Start combines setup and call one, including lazy packing. Later pools calls two and three by matching seed and call index. Those observations share a matrix and are correlated. All ratios are medians of paired baseline time divided by D time. Above one favours D. Parentheses give D wins over the number of pairs. Ratios of the time medians need not agree with the paired ratios.

The machine ran Windows x64, CPython 3.12.10, Intel family 6 model 142, sequential oneMKL and GMP 6.3.0. Timings are local observations with uncontrolled clocks, scheduling and affinity. The sizes overlap development pilots. Seeds are fresh. Cold module loading, other adversarial distributions, peak RSS and sustained throughput are outside the timed comparison. No inference about other CPUs, all possible FLINT configurations or unrelated matrix shapes follows.


## Verification and reproduction

The [test suite](stage19-test.py) checked 18,567 signed conversions over 513 byte widths, including 330-bit boundaries, 458 partition intervals and 8,838 scalar outputs. It independently verifies the cut bounds and maximality, the inherited interpolation identities, endpoint and cancellation cases, transitions through zero, mutation, invalid inputs, missing DLL fallback, one and four workers, and the maximum side 512. The Stage 18 suite also passed (9,747 conversions and 15,348 scalar results). The benchmark script checks method tags and the seed and order schedule on replay. Timing files are write-once.

Start with the [Stage 18 prerequisites](STAGE18.md), including the Stage 18 DLL, Zig 0.14.1 and the pinned FLINT wheel for comparisons. Use an AVX2 Windows x64 host for native tests. Replay only requires Python with the checked-in scripts and data.

```powershell
python -B build19.py
python -B stage19-test.py
python -B stage18-test.py
python -B stage19-bench.py stage19-results.json --report
python -B stage19-stress.py stage19-stress.json --report
python -B stage19-bench.py local-main19.json
python -B stage19-stress.py local-stress19.json
```

```python
import select19
name, plan = select19.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    left, right = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

Use one serial caller per plan. T22-4 identifies the new four-worker path. If the Stage 19 build or its prerequisites are unavailable, the wrapper delegates to the previous selector.
