# Stage 21 · Six-way Toom on fully random dense inputs

**Reuse pays.** With a prepared matrix the new opt-in path beat Stage 20 on all 64 paired repeat calls. The median paired speedup was 1.508×, equivalent to about one-third less time per repeat. The price was higher setup cost. Setup plus the first call lost 31 of 32 comparisons. For a single call the published wrapper keeps Stage 20.

Over full batches including setup, three products and release, Stage 21 won 26 of 32 against Stage 20 with a median paired speedup of **1.080×**. That falls short of the 1.10–1.20× goal overall. At side 320 it reached 1.184× with eight wins out of eight. At side 192 it split the wins and lost narrowly on the median ratio. Both other shapes gained about 7%. Stage 21 also won 32 of 32 batches against the earlier 20-bit Toom comparison (1.194×) and 32 of 32 against the native FLINT integration (1.725×).

## Matched timings

Times are medians in milliseconds. Batch includes setup, all three two-column products and release. Start combines setup and call one, including lazy matrix conversion. Later compares calls two and three separately, matched by seed and index. These two observations share a matrix and are correlated. Each ratio is the median of paired baseline time divided by Stage 21 time, with Stage 21 wins in parentheses. A ratio above one favours Stage 21. A ratio of the displayed time medians can differ. Pooled ratios weight each of the four shapes equally by trial count.

The side lengths 192, 256, 320 and 257 correspond to 3072, 4096, 4096 and 3584 bits respectively.

| Side | Phase | 20 ms | Toom-3 (20 bits) ms | FLINT ms | 21 ms | 20/21 | Toom-3/21 | FLINT/21 |
|---:|:---|---:|---:|---:|---:|---:|---:|---:|
| 192 | Batch | 95.91 | 103.51 | 153.54 | 96.37 | 0.992 (4/8) | 1.093 (8/8) | 1.541 (8/8) |
| 192 | Start | 37.95 | 43.79 | 63.33 | 50.02 | 0.758 (0/8) | 0.900 (0/8) | 1.247 (8/8) |
| 192 | Later | 26.10 | 28.83 | 44.68 | 18.56 | 1.421 (16/16) | 1.554 (16/16) | 2.371 (16/16) |
| 256 | Batch | 256.29 | 288.53 | 413.31 | 235.61 | 1.072 (8/8) | 1.218 (8/8) | 1.737 (8/8) |
| 256 | Start | 98.98 | 113.64 | 161.43 | 118.42 | 0.842 (0/8) | 0.970 (3/8) | 1.376 (8/8) |
| 256 | Later | 72.06 | 85.64 | 123.90 | 48.80 | 1.506 (16/16) | 1.738 (16/16) | 2.502 (16/16) |
| 320 | Batch | 419.56 | 466.79 | 643.24 | 357.45 | 1.184 (8/8) | 1.339 (8/8) | 1.816 (8/8) |
| 320 | Start | 158.97 | 183.07 | 255.45 | 180.85 | 0.914 (1/8) | 1.034 (6/8) | 1.440 (8/8) |
| 320 | Later | 120.98 | 135.46 | 194.70 | 72.48 | 1.654 (16/16) | 1.840 (16/16) | 2.701 (16/16) |
| 257 | Batch | 214.30 | 241.90 | 348.57 | 207.08 | 1.073 (6/8) | 1.154 (8/8) | 1.708 (8/8) |
| 257 | Start | 84.15 | 98.66 | 145.07 | 105.44 | 0.826 (0/8) | 0.918 (1/8) | 1.389 (8/8) |
| 257 | Later | 60.07 | 69.65 | 102.79 | 41.10 | 1.468 (16/16) | 1.649 (16/16) | 2.532 (16/16) |

## How the six-way calculation works

[Stage 21](select21.py) reuses Stage 20's compact and residual dispatch. Its new [native backend](exact21.c) applies only when a call reaches the wide dense path, n ≥ 192, and the declared width is at least 3072 bits. It requires the Stage 19 prerequisites and the new DLL. Plans declared with `uses=1` delegate to Stage 20. That guard was added after observing first-call costs. All timed plans declare three uses and run the same six-way path tested before the guard. Earlier selectors and fast defaults are unchanged.

Write w = floor((bits + 8)/8) for the signed storage width in bytes, B = 2²³ and t = floor(8w/138) + 1. A number becomes six consecutive blocks of t balanced digits each, representing a degree-five polynomial evaluated at X = Bᵗ. The same block spacing is used for the two vectors. For a point (x,y), evaluate block h with weight xʰ y⁵⁻ʰ. This includes infinity as (1,0) without dividing by zero. The eleven pairs are

```text
(0,1)  (1,0)  (1,1)  (-1,1)  (2,1)  (-2,1)
(1,2)  (-1,2)  (3,1)  (-3,1)  (1,3)
```

* **Carry before multiplication.** Evaluate the cross-block linear combinations as integers, propagating balanced carries inside each point. One extra digit holds the last carry. This allows the same t+1 digit planes at every point. The plan materialises all eleven matrix evaluations once and reuses them for later vectors.
* **Multiply and carry again.** At each point, each worker computes the convolution of its row block with the two panel columns. Each of the t+1 matrix planes is multiplied by the whole two-column digit panel in one GEMM. Accumulate the exact partial dots into signed integer bands. Carry those bands again before applying the interpolation weights. Unlike Stage 19, no data-dependent inner-dimension cuts are needed.
* **Interpolate the whole integers.** The product map has degree ten. Invert the eleven-point evaluation matrix once with exact rational arithmetic, transpose the inverse into point-major order and scale by 1,008,000. Add shifted point products at multiples of t digits. After signed carry propagation, check sign extension and divide each **complete** scaled output by 1,008,000 in Python, rejecting any nonzero remainder. Carries between digits mean an individual digit need not be divisible by the denominator.

The six-way split uses standard Toom-Cook interpolation. It reduces the number of digit multiplications here at the cost of a larger cached representation. It makes no claim of new asymptotic complexity or mathematical priority.

### Numerical bounds

For the supported dense widths, 23 ≤ t ≤ 30 and 138t ≥ 8w + 2. Let H = B/2 = 2²². Every balanced digit lies in [−H,H−1].

1. The largest evaluation row has absolute sum 364. With a carry bounded by 364, even adding H for rounding gives at most 364H + 364 + H < 2³¹ in magnitude. The new carry stays within 364 and fits in the extra digit. Zero and infinity can simply copy the corresponding end block.
2. A single dot has absolute product sum at most 512H² = 2⁵³. Ordinary binary64 dot products or FMAs therefore give exact integer results for any partial-sum order. This assumes no reduced-precision or transformed multiplication inside the BLAS. Each convolution coefficient receives at most 31 such dots. Even including carry its magnitude is below 2⁵⁹.
3. A normalised point operand has magnitude less than Bᵗ⁺¹, so the extra carry after 2(t+1) product digits has magnitude at most 513. The largest absolute scaled interpolation weight is 52,920,000. Even the conservative sum of all 121 absolute weights times H is below 2⁵⁵. This bounds every partial reconstruction. The subsequent carry stays well inside signed 64 bits.
4. The output uses floor((12t + 4) × 23 / 8) signed bytes. At every supported w it fits the full scaled absolute sum 1,008,000 × 512 × 2^(16w−2). The inherited signed-input checks, Windows x64 two's-complement casts, arithmetic right shifts, stock CPython 3.12 representation and sequential oneMKL assumptions still apply.

### Arithmetic and memory

The Stage 20 wide path uses Stage 19's three blocks of u digits and five points. Its cuts subdivide inner products without repeating terms. The new path uses eleven products with t+1 digits. Counts are 5u² versus 11(t+1)² per original scalar product. They exclude conversions, extra additions, carries, interpolation and exact division. The new path makes 11(t+1) GEMM calls per worker. The table includes the 512 boundary for sizing and correctness only.

| Side | Bits | u | t | Old pairs | New pairs | Reduction | Old MiB | New MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 192 | 3072 | 47 | 23 | 11045 | 6336 | 42.6% | 19.83 | 37.13 |
| 256 | 4096 | 63 | 30 | 19845 | 10571 | 46.7% | 47.25 | 85.25 |
| 320 | 4096 | 63 | 30 | 19845 | 10571 | 46.7% | 73.83 | 133.20 |
| 257 | 3584 | 55 | 27 | 15125 | 8624 | 43.0% | 41.57 | 77.60 |
| 512 | 4096 | 63 | 30 | 19845 | 10571 | 46.7% | 189.00 | 341.00 |

Storage covers cached 32-bit matrix planes alone. It excludes the Python inputs, panel, worker scratch and any retained compact layout. Stage 21 allocates an anonymous mapping held by a ctypes view until plan closure. Peak RSS was not measured. At side 256 the matrix alone grows by 38 MiB. Long-lived plans switching between structured and dense inputs may keep both layouts.

## Benchmark design

The [harness](stage21-bench.py) uses the existing [generator](stage15-bench.py) with fresh seeds. Every entry has an independent sign, the top magnitude bit set and random lower bits. The three historical dense shapes were used for development. Side 257 at 3584 bits was reserved for the matched comparison. Four- and five-way variants were also piloted. The six-way version was selected for reuse, then fixed before collecting the matched data. The pilots are excluded from the reported statistics.

Each shape uses eight fresh matrices, each shared by all four methods with three independent vector pairs. Method order follows two balanced sets of four orders. Each method occupies each position twice and every ordered pair of neighbours occurs twice. The [raw file](stage21-results.json) records setup, three calls and release in nanoseconds. All Python outputs are compared with direct Python integer sums outside timing. An untimed trial warms modules, the interpolation table and DLLs. First-call figures therefore include plan-specific matrix preparation but exclude cold process startup.

* A uses Stage 20, confirmed on its T22-4 route.
* B uses Stage 18 with its experimental three-way, 20-bit Toom kernel.
* C uses the [native FLINT bridge](flint17.py) with four row blocks in one process and one internal thread per block.
* D uses the Stage 21 six-way, 23-bit kernel with four workers.

The single machine runs Windows x64, CPython 3.12.10, Intel family 6 model 142, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Clocks and affinity were uncontrolled. These timings describe the tested integrations only. The new path has not been timed on every width, CPU, worker count, structured distribution or longer service workload. Cold loads and one-off applications can cost substantially more than warmed repeated calls.

## Verification and use

All 196,800 scalar outputs across the 32 timed trials matched direct Python integer sums. The [Stage 21 tests](stage21-test.py) check all 396 products of input monomials against output coefficients, the bounds at all 129 eligible signed byte widths and 56,760 point evaluations against an independent Python block decomposition. Each evaluation checks both native representations. The end-to-end tests passed 9,222 scalar comparisons including an exact 2⁵³ partial dot at side 512, signed limits, cancellation, mutation, invalid inputs, one and four workers, switches to reduced and constant products, closure, and both missing-adapter and single-use fallback. The [Stage 20 regression suite](stage20-test.py) passed 373,455 reconstructed entries and 18,448 scalar outputs. The tests are finite checks, not formal certification of native code.

Start with the [Stage 19 build prerequisites](STAGE19.md), including Zig 0.14.1 on AVX2 Windows x64. Use the pinned FLINT build for the benchmark. Report mode needs only the checked-in scripts and Python. Fresh measurements require a new filename.

```powershell
python -B build21.py
python -B stage21-test.py
python -B stage20-test.py
python -B stage21-bench.py stage21-results.json --report
python -B stage21-bench.py local-main21.json
```

```python
import select21
name, plan = select21.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    for x, y in pairs:
        left, right = plan(x, y)
        print(getattr(plan, "last", name))
finally:
    plan.close()
```

Use one serial caller per plan. T6x23-4 identifies the new four-worker route. Give the intended number of uses explicitly. Three calls were measured, so no universal break-even count is established for two calls or for untested shapes.
