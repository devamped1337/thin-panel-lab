# Stage 18 · Intermediate widths and a three-way dense experiment

The six changed compact cases won **28 of 36** three-call batches versus Stage 17 and **33 of 36** versus native FLINT. With a 256-square full 4096-bit matrix and mixed vectors the paired medians were 1.167× and 1.332×, with six wins each. Reversing the distribution gave only three wins against Stage 17 and the later calls lost narrowly to FLINT. The quarter and half cases together won 10 of 12 against Stage 17 and 11 of 12 against FLINT.

The dense experiment won 12 of 18 batches versus Stage 17 and 18 of 18 versus FLINT. It lost on median batch time to Stage 17 at side 320. At side 256 the batch ratio was 1.062× but the later-call ratio was 0.989× with only five wins in 12 comparisons. Leave it **off by default**. The unchanged mixed/mixed controls also recorded slower median batches than Stage 17 at both sizes. Two runs per control are too few to infer a regression or a gain.

## What changed

The opt-in [selector](select18.py) reuses Stage 17's synchronous, serial-call plan interface and the existing exact integer engines. No change to earlier selectors or fast defaults. Without the Stage 18 build, the Stage 17 adapter or Windows AVX2 support it delegates to Stage 17. The AVX2 guard applies to this build as a whole. Neither product path requires FLINT.

* With nominal capacity `c = ceil(bits/64)`, define `u` and `v` as mean occupied limbs per matrix entry and vector entry respectively, divided by c. These measure magnitude lengths, with zero contributing zero. When GMP is enabled and available, n ≥ 64, c ≥ 16 and 3uv ≤ 1, use low-level GMP limb operations in place of the previous high-level multiply-add decision. Use the split loop S for two short averages (both ≤ 1/3) and L otherwise. S separates small values and long-value corrections. L accumulates positive and negative products separately. At other widths the selector retains the old backend criteria, with the same short-average guard on S. These are empirical choices. They cannot see where long terms line up.
* Compact matrices with at least one million occupied words and multiple workers get a parallel count and pack by disjoint row ranges. Each range keeps its own limb array alive with the shared descriptor table. This trades an extra scan and a thread pool for parallel conversion. Matrix packing is lazy and charged to the first call using that representation. A plan switching between compact and dense inputs may retain both representations.
* Dense products follow Stage 17 unless `toom=True` is requested and the dense route is selected at n ≥ 192 and bits ≥ 3072. Only then does the [experimental kernel](exact18.c) replace the dense calculation. The benchmark explicitly requests this option to reproduce every tested route. The switch was added after measuring the candidate.

## Exactness and cost of the dense experiment

Use w = floor((bits + 8)/8) signed input bytes, t = floor(8w/60) + 1, k = 3t. Two CPython base-2³⁰ magnitude digits yield three balanced base-2²⁰ digits after applying the sign and carry. Each digit has absolute value at most 2¹⁹. There is room for the last carry because 20k exceeds 8w by at least four bits. The panel uses the existing signed byte decoder.

Split at t and 2t digits and evaluate both quadratics at 0, infinity (leading coefficient), 1, −1 and 2. Multiply at each point, then combine with integer weights scaled by six. The test checks all 45 input-monomial/output-coefficient identities against the C tables. Each convolution coefficient accumulates at its final offset before division. The kernel rejects a nonzero remainder before propagating signed carries.

* For evaluation row absolute sum a in (1, 1, 3, 3, 7), drain after at most floor(2¹⁵/(n a²)) matrix planes. This is at least one for n ≤ 512. Each floating-point coefficient then has absolute product sum at most 2⁵³. This assumes ordinary binary64 dot products, including their partial sums, without reduced precision or transformed multiplication.
* Across drains a coefficient has absolute product sum at most n t a² 2³⁸. Weighting each evaluation by the absolute row sum of the scaled inverse gives a conservative total factor of 326. Thus every intermediate integer numerator is bounded by 326 × 512 × 69 × 2³⁸ < 2⁶². Dividing by six and adding the preceding carry stays inside signed 64 bits. Output storage floor((2k+1)20/8) bytes covers the worst-case signed sum of 512 products at every supported input width.
* At 256 × 4096 bits the old depth-one layout has two 94-digit blocks at 22 bits. The three-way layout uses three 69-digit blocks at 20 bits. Per scalar product the digit-pair count falls from 3 × 94² = 26,508 to 5 × 69² = 23,805 (10.2%). GEMM calls per row partition rise from 282 to 345, the stored matrix grows from 188 to 207 planes and the point at 2 drains more often. This is a standard Toom-Cook trade-off. The experiment makes no claim of new multiplication theory.

## Measurement

[Main data](stage18-results.json) and [extra dense cases](stage18-extra.json) contain all five phase timings per method in nanoseconds. [Replay script](stage18-bench.py) checks shape, seed, method order and positive timing slots. The host was Windows x64, stock CPython 3.12.10, Intel family 6 model 142, sequential oneMKL, GMP 6.3.0 and the pinned FLINT 3.6.0 build. All methods use up to four workers in one process.

A is unmodified Stage 17 with the large-matrix guard, B is [native FLINT](flint17.py) with four independent row blocks and one internal thread each, and C is Stage 18 with the experimental switch on. Both compact paths and FLINT use the Stage 17 native scheduler and output converter. The dense experiment uses a Python thread pool. This comparison covers these specific integrations. It does not establish the fastest possible FLINT configuration.

Each trial uses one fresh matrix and three fresh vector pairs shared by all methods. Full entries are random signed magnitudes with the top bit set. Mixed, Quarter and Half use one long entry per 16, four and two positions respectively, rounding up, with 32-bit magnitudes elsewhere. Every row and vector is shuffled separately. All Python integer reference sums are computed outside the timer. Every output of every timed method is compared to them. The seven main cases and two additional dense cases each run once per permutation of ABC with new seeds. The three unchanged controls have only ABC and CBA. Two small untimed batches warm the modules. Clocks, scheduler and affinity are uncontrolled.

Times are medians. Ratios are medians of paired baseline time divided by candidate time, with candidate wins in parentheses. Above one favours Stage 18. The ratio of two displayed medians can differ or even point the other way. Results on this single host are exploratory. Several pilot variants informed the choices, and both the algorithm and packing changed together on some shapes. No causal attribution to an individual change, sustained throughput, cold startup or peak memory claim follows.

## Whole batch including setup, three calls and release

| Side | Bits | Matrix / vectors | Path | Stage 17 ms | Native FLINT ms | Stage 18 ms | 17/18 | FLINT/18 |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / Full | L4 | 12.00 | 12.84 | 9.98 | 1.145 (6/6) | 1.178 (6/6) |
| 200 | 1024 | Full / Mixed | L4 | 18.08 | 23.27 | 17.05 | 1.036 (3/6) | 1.356 (6/6) |
| 256 | 4096 | Full / Full | T4 | 419.20 | 603.94 | 391.77 | 1.062 (4/6) | 1.449 (6/6) |
| 256 | 4096 | Mixed / Full | L4 | 57.17 | 58.15 | 57.18 | 1.017 (3/6) | 1.039 (4/6) |
| 256 | 4096 | Full / Mixed | L4 | 92.13 | 104.47 | 77.85 | 1.167 (6/6) | 1.332 (6/6) |
| 160 | 1536 | Quarter / Quarter | S4 | 10.82 | 11.07 | 9.57 | 1.095 (5/6) | 1.119 (5/6) |
| 160 | 1536 | Half / Half | L4 | 20.03 | 20.74 | 17.76 | 1.081 (5/6) | 1.163 (6/6) |
| 200 | 1024 | Mixed / Mixed | S4 | 5.70 | 7.08 | 6.60 | 0.908 (1/2) | 1.126 (1/2) |
| 256 | 4096 | Mixed / Mixed | S4 | 17.72 | 20.40 | 18.39 | 0.968 (1/2) | 1.114 (2/2) |
| 200 | 1024 | Full / Full | D14 | 33.49 | 50.75 | 31.92 | 1.051 (2/2) | 1.591 (2/2) |
| 192 | 3072 | Full / Full | T4 | 147.54 | 220.70 | 138.03 | 1.062 (5/6) | 1.641 (6/6) |
| 320 | 4096 | Full / Full | T4 | 680.78 | 892.36 | 694.99 | 0.989 (3/6) | 1.379 (6/6) |

## Later calls only

Call two and call three share the same prepared matrix and are correlated. These comparisons pair by both seed and call index. In particular, the large quarter-width repeat gain excludes packing and the first call.

| Side | Bits | Matrix / vectors | Path | Stage 17 ms | Native FLINT ms | Stage 18 ms | 17/18 | FLINT/18 |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / Full | L4 | 2.762 | 2.616 | 2.395 | 1.150 (11/12) | 1.059 (7/12) |
| 200 | 1024 | Full / Mixed | L4 | 3.027 | 3.264 | 2.393 | 1.319 (12/12) | 1.372 (12/12) |
| 256 | 4096 | Full / Full | T4 | 125.277 | 182.442 | 115.880 | 0.989 (5/12) | 1.483 (12/12) |
| 256 | 4096 | Mixed / Full | L4 | 17.319 | 16.792 | 16.530 | 1.037 (9/12) | 0.997 (5/12) |
| 256 | 4096 | Full / Mixed | L4 | 17.488 | 18.130 | 16.630 | 1.062 (11/12) | 1.084 (10/12) |
| 160 | 1536 | Quarter / Quarter | S4 | 2.333 | 1.989 | 1.655 | 1.376 (12/12) | 1.223 (12/12) |
| 160 | 1536 | Half / Half | L4 | 4.846 | 4.800 | 4.575 | 1.062 (11/12) | 1.076 (11/12) |
| 200 | 1024 | Mixed / Mixed | S4 | 0.750 | 0.776 | 0.604 | 1.243 (3/4) | 1.337 (3/4) |
| 256 | 4096 | Mixed / Mixed | S4 | 3.025 | 3.587 | 2.982 | 0.948 (1/4) | 1.173 (4/4) |
| 200 | 1024 | Full / Full | D14 | 7.173 | 12.808 | 6.801 | 1.040 (2/4) | 1.833 (4/4) |
| 192 | 3072 | Full / Full | T4 | 41.490 | 62.469 | 40.377 | 1.021 (7/12) | 1.639 (12/12) |
| 320 | 4096 | Full / Full | T4 | 204.478 | 266.618 | 197.901 | 1.025 (7/12) | 1.348 (11/12) |

## Verification and use

Across the 60 recorded trials all 239,616 scalar outputs matched. The [new tests](stage18-test.py) checked the interpolation and bounds, 9,747 digit conversions over 513 byte widths, and 15,348 end-to-end scalar outputs. Cases include signed storage endpoints, large balanced digits, input mutation, cancellation, repeated transitions through zero, one and four workers, invalid values, fallback and the maximum side 512. The Stage 17 regression suite passed 32,254 comparisons. These checks rely on private CPython and GMP layouts and the existing oneMKL assumptions. They are not a formal proof of compiled code.

Start with the [Stage 17 prerequisites](STAGE17.md), including its DLLs and the pinned FLINT wheel for benchmarking. Build with the same Zig 0.14.1 setup on an AVX2 Windows x64 machine. Report mode only needs Python and the checked-in files. Use new filenames to rerun measurements.

```powershell
python -B build18.py
python -B stage18-test.py
python -B stage17-test.py
python -B stage18-bench.py stage18-results.json --report
python -B stage18-bench.py stage18-extra.json --report
python -B stage18-bench.py local-main.json
python -B stage18-bench.py local-extra.json --extra
```

```python
import select18
name, plan = select18.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    left, right = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

Pass `toom=True` to test the dense candidate. Make serial calls on each plan and close it after use.
