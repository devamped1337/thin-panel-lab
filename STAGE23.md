# Stage 23 · Does a deeper split pay for itself?

**Keep [Stage 22](STAGE22.md) for short dense batches. Try eight-way only when the same large matrix is used repeatedly.** This closes the split study. Neither new kernel changes a default.

In the three-call grid, seven-way beat six-way in 8 of 32 batches and eight-way in 0 of 32. Median paired six-way time divided by candidate time was 0.969× and 0.908× respectively. Both built their caches more slowly on every matrix. But once the cache existed they won 50 and 47 of the 64 repeat calls. At twelve calls on side 320, both recovered setup cost on all four new matrices. Eight-way gave a median 1.091× end-to-end speedup there. Four trials at a single size are too little evidence for automatic switching.

## Three calls on each fresh matrix

The [main records](stage23-results.json) cover 32 matrices. A is the packed six-way Stage 22 kernel, B and D are the seven- and eight-way candidates, and C is the [native FLINT bridge](flint17.py). Six-way beat this FLINT configuration on all 32 batches with a median paired speedup of 2.005×. This replicates the earlier comparison on new seeds. It does not establish the fastest possible FLINT setup.

Times are medians in milliseconds. Ratios divide six-way time by the candidate time for the same matrix and call index, then take the median. Above one favours the deeper split. Parentheses give the candidate's wins. The quotient of the displayed time medians can differ, even in direction. For instance at side 257 the seven-way batch time median is lower, but the candidate won only three matched pairs out of eight.

* Batch includes setup, all calls and release.
* Build is the first worker task that converts and caches the matrix. It includes thread pool creation and first writes but excludes the plan snapshot and mapping reservation. It sits inside the first call. FLINT does not expose the same interval.
* Start combines plan construction and the first call.
* Later matches calls two and three separately. They share the same matrix. Averaging those two calls within each matrix before pairing still gives seven-way 26 of 32 wins (1.063×) and eight-way 24 of 32 (1.049×). Neither statistic includes the build.

| Side | Phase | Six ms | Seven ms | Eight ms | FLINT ms | Six/seven | Six/eight |
|---:|:---|---:|---:|---:|---:|---:|---:|
| 192 | Batch | 82.87 | 88.82 | 93.97 | 150.23 | 0.936 (0/8) | 0.897 (0/8) |
| 192 | Build | 20.20 | 26.48 | 31.08 | — | 0.776 (0/8) | 0.663 (0/8) |
| 192 | Start | 40.87 | 47.05 | 51.36 | 62.62 | 0.874 (0/8) | 0.808 (0/8) |
| 192 | Later | 18.11 | 17.94 | 17.82 | 43.71 | 1.003 (9/16) | 1.010 (9/16) |
| 256 | Batch | 199.88 | 203.02 | 217.82 | 414.59 | 0.983 (2/8) | 0.919 (0/8) |
| 256 | Build | 45.10 | 59.58 | 69.36 | — | 0.747 (0/8) | 0.632 (0/8) |
| 256 | Start | 92.23 | 105.62 | 116.60 | 167.54 | 0.899 (0/8) | 0.787 (0/8) |
| 256 | Later | 45.72 | 41.90 | 42.37 | 120.44 | 1.050 (13/16) | 1.064 (13/16) |
| 320 | Batch | 295.31 | 310.93 | 335.49 | 628.19 | 0.966 (3/8) | 0.889 (0/8) |
| 320 | Build | 69.74 | 95.62 | 113.56 | — | 0.737 (0/8) | 0.654 (0/8) |
| 320 | Start | 143.76 | 163.74 | 182.12 | 264.43 | 0.901 (0/8) | 0.792 (0/8) |
| 320 | Later | 65.00 | 61.58 | 63.56 | 185.58 | 1.076 (13/16) | 1.012 (11/16) |
| 257 | Batch | 175.51 | 174.73 | 187.60 | 341.13 | 0.987 (3/8) | 0.922 (0/8) |
| 257 | Build | 40.56 | 53.98 | 61.93 | — | 0.737 (0/8) | 0.655 (0/8) |
| 257 | Start | 83.15 | 93.10 | 101.51 | 143.65 | 0.877 (1/8) | 0.814 (0/8) |
| 257 | Later | 39.21 | 34.38 | 36.61 | 102.93 | 1.133 (15/16) | 1.066 (14/16) |

## Arithmetic and cache sizes

| Side | Bits | Six MiB | Seven MiB | Eight MiB | Six pairs | Seven pairs | Eight pairs |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 192 | 3072 | 27.105 | 27.352 | 27.387 | 6288 | 5447 | 4726 |
| 256 | 4096 | 62.625 | 63.813 | 65.000 | 10509 | 9224 | 8341 |
| 320 | 4096 | 97.852 | 99.707 | 101.563 | 10509 | 9224 | 8341 |
| 257 | 3584 | 56.879 | 56.753 | 57.383 | 8568 | 7226 | 6422 |

At 4096 bits seven-way removes 12.2% of the issued digit pairings and eight-way removes 20.6%. The matrix caches grow by 1.9% and 3.8% respectively versus Stage 22. These storage figures are checked against the live cache sizes. For perspective, at side 256 both caches remain below [Stage 21's](STAGE21.md) 85.25 MiB. Peak working sets were not measured for Stage 23.

## Twelve calls on each fresh matrix

The [long run](stage23-long.json) used four new 320 × 320 matrices with 4096-bit entries and twelve fresh two-column panels each. Both candidates beat Stage 22 on all four complete batches. Eight-way was fastest in three. Seven-way won the other. The median paired speedups over six-way were 1.074× and 1.091× for seven and eight respectively.

| Side | Phase | Six ms | Seven ms | Eight ms | FLINT ms | Six/seven | Six/eight |
|---:|:---|---:|---:|---:|---:|---:|---:|
| 320 | Batch | 976.33 | 886.29 | 871.59 | 2356.10 | 1.074 (4/4) | 1.091 (4/4) |
| 320 | Build | 73.63 | 92.78 | 106.36 | — | 0.769 (0/4) | 0.702 (0/4) |
| 320 | Start | 152.81 | 164.64 | 179.51 | 267.25 | 0.905 (1/4) | 0.845 (0/4) |
| 320 | Later | 70.03 | 63.49 | 61.34 | 187.90 | 1.107 (37/44) | 1.143 (41/44) |

Here are the complete batch times in milliseconds, including release.

| Seed | Order | Six | Seven | Eight | Six/seven | Six/eight |
|---:|:---|---:|---:|---:|---:|---:|
| 231502 | ABDC | 1070.69 | 996.49 | 941.90 | 1.074 | 1.137 |
| 231602 | BCAD | 912.85 | 850.11 | 886.80 | 1.074 | 1.029 |
| 231702 | CDBA | 1039.82 | 899.30 | 850.08 | 1.156 | 1.223 |
| 231802 | DACB | 895.32 | 873.28 | 856.39 | 1.025 | 1.045 |

The six-way time on one repeat call in the first trial reached 123 ms. That variability matters. Even with balanced order the methods run at different times. Across the four matrices the eight-way batch speedup ranges from 1.029× to 1.223×. The 44 later calls represent only four independent matrices. Averaging repeat time within each matrix gives median paired ratios of 1.130× and 1.158× for seven and eight. These measurements support trying deeper splits with sustained reuse on this host. They do not locate a break-even call count or establish how often the benefit generalises.

## What changed

The [experimental selector](select23.py) takes an explicit seven- or eight-way split. It retains Stage 20's structured-data checks, Stage 22's input decoder and packed cache format, and the established single-use fallback. The previous selectors, build targets and fast defaults are unchanged. Both new routes require the native adapter, n ≥ 192, bits ≥ 3072, reuse, and a call that actually reaches dense dispatch.

### Point choice and exact interpolation

Write B = 2²³ and H = B/2. A d-way split represents an input as a polynomial of degree at most d−1 in X = Bᵗ. Evaluate its homogeneous form at m = 2d−1 points. Point (x,y) gives input weights xʲ y^(d−1−j). The product has degree 2d−2. The common eight points are zero, infinity, ±1, ±2 and ±1/2.

The [finite search](stage23-points.py) picks from the twelve additional points ±3, ±1/3, ±3/2, ±2/3, ±4 and ±1/4. It enumerates all 792 five-point extensions for d = 7 and all 792 seven-point extensions for d = 8. It minimises a conservative bound on **unshifted** reconstruction weights, then the common scale, evaluation norm, largest weight and lexicographic extension. This is a numerical criterion over a fixed family. It makes no claim of fastest point set, optimal rank, or new multiplication theory.

| Split | Additional points | Common scale | Maximum absolute scaled inverse entry |
|---:|:---|---:|---:|
| 7 | −3, −1/3, 2/3, −2/3, −4 | 558,835,200 | 58,879,497,600 |
| 8 | 3, −3, 1/3, −1/3, −3/2, −2/3, −4 | 18,162,144,000 | 9,234,441,216,000 |

For a selected point (x,y), form the product of the linear factors (bX−aY) for every other point (a,b), divided by the product of (bx−ay). This basis polynomial is one at its own point and zero at the others. Take the least common multiple of the denominators to make all weights integral. The [kernel](exact23.c) carries each point product before applying the scaled inverse. After the final carry it checks sign extension. Python divides the complete signed result by the common scale and rejects any nonzero remainder.

### Why deeper splits need different bounds

* The 23-bit digit bound is unchanged. At the first eight points, the sum of absolute weights is at most 255. Accumulating the evaluated input digits plus rounding and carry fits signed 32 bits. The remaining points reach 5,461 and 21,845 for seven and eight blocks, respectively. They use signed 64-bit evaluation. Interval checks propagate both endpoint carries for up to 26 digits. The first two carries are zero. The next six **final** carries fit signed bytes, and the rest fit signed 16-bit words.
* The first certificate incorrectly required every intermediate carry at the six narrow points to fit a signed byte. At −2 with eight blocks, two successive columns alternating H−1 and −H across blocks give carries 127 and **128**. The kernel keeps intermediate carries in 32 bits or a double. Only the last carry gets packed. To check it, let U = B^(dt−1). All lower centred digits together have magnitude less than U, so the final input digit has magnitude at most floor(2^(8w−1)/U)+1. For eight blocks, 23dt exceeds 8w by at least eight bits, bounding that digit by 16,385. The corrected test uses the width-specific limit on the last step and includes the +128 example at every width. No timed code changed.
* With ordinary binary64 dot products, including FMA, the absolute product sum is at most 512H² = 2⁵³. Reduced precision or transformed BLAS products are outside this assumption. At most 27 such dots contribute to a band coefficient. Even with carries this fits under 2⁵⁹. The extra carry after 2(t+1) digits has magnitude at most 513 because the point operands have magnitude below B^(t+1).
* Seven-way interpolation can use the signed 64-bit scaled weights directly. In the eight-way case even one scaled weight times H could exceed signed 64 bits. Decompose every weight as low + B × high, with −H ≤ low < H. Add the high product one radix position later. This is exact integer arithmetic. The extra position fits the existing output stride.
* Each output block receives a point product spanning at most 2t+4 digit positions after the shift. At most three neighbouring blocks overlap. Sum the absolute low and high weights for those three blocks across all points and multiply by H. The [numeric checks](stage23-test.py) verify that bound plus 2⁴⁰ for carry stays below 2⁶⁰. They also check every monomial pair against each recovered coefficient, and the scaled output width at all 129 eligible signed byte widths. These are finite checks against the actual tables, not a formal verification of compiled code.

### Packed storage and work

For w = floor((bits+8)/8) signed input bytes, t = floor(8w/(23d))+1 and k = dt. Only floor(8w/23)+1 digits can be needed, including the guard. The last block has s = k−floor(8w/23)−1 unused upper planes. The deeper splits omit these zero planes at infinity and omit the zero carry columns of the right operand at zero and infinity. Stage 22 is timed unchanged. Consequently this compares the complete implementations, including trimming, rather than isolating split depth.

The new packed matrix costs 3(mt−s)+4d−12 bytes per entry. It issues (m−2)(t+1)² + t² + (t−s)² digit pairings per scalar product. Stage 22 issues 11(t+1)²−2(t+1) at its own t. These figures count dot-product terms, excluding evaluation, packing, carry propagation, reconstruction and division. The byte figures describe the retained matrix mapping alone. They do not measure total process memory.

## Protocol and limitations

The [harness](stage23-bench.py) uses the same inputs for all four methods within each trial. The [original generator](stage15-bench.py) makes full-width magnitudes with independent signs and random lower bits. The longer run adds nine new random pairs per matrix with a separate seed. All output coordinates are compared to Python sums on the original inputs outside the timer. Input creation, reference sums and garbage collection before each method are excluded. Matrix snapshot, lazy conversion, panel preparation, multiplication, interpolation, exact division, Python output conversion and release all count in batch time.

Four balanced orders place every method in every position once, with each ordered neighbour pair once. The main grid repeats that design twice per shape. The long run uses it once with independent matrices. One untimed trial in each process warms the DLLs and tables. Point selection used integer bounds. Preliminary runs informed the choice of implementation and are excluded. The long-run size was chosen before collecting the main data. The four main shapes have all appeared in earlier stages.

All timings are from one Windows x64 host with CPython 3.12.10, Intel family 6 model 142, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Each method has a four-worker cap. FLINT uses four independent row blocks and one internal thread per block. Clocks, paging and affinity are uncontrolled. The arithmetic assumes the same private CPython layout, machine integer semantics and ordinary full-precision binary64 BLAS as [Stage 22](STAGE22.md). The finite checks are evidence for these implementations, not a formal correctness proof or a prediction for other machines.

## Verification

* [Stage 23 tests](stage23-test.py) passed 231,168 point comparisons and 16,910 scalar output checks. They independently reconstruct the packed values, compare both panel columns, exercise a dot at the exact binary64 limit of 2⁵³, and check fallback, cache reuse, input validation and release. The interpolation tests cover all 1,597 basis-pair coefficient identities across both splits.
* The unchanged [Stage 22 tests](stage22-test.py) passed 85,371 cached evaluations and 9,222 scalar outputs.
* All four methods matched the exact Python reference on every timed batch, totalling 319,680 scalar results across methods. Replaying the saved logs and an independent recalculation agreed on route, balanced positions and neighbours, cache sizes, paired wins and timing ratios. Replaying timings alone cannot check arithmetic because the logs omit the output vectors.

## Reproduction

Use the [Stage 22 prerequisites](STAGE22.md) with the Stage 22 DLL already built. Building the new DLL requires the project's Zig toolchain and an AVX2 Windows x64 host. The timings require the pinned FLINT setup. Replaying the saved reports does not require timing again. Give new measurements fresh filenames.

```powershell
python -B build23.py
python -B stage23-points.py
python -B stage23-test.py
python -B stage22-test.py
python -B stage23-bench.py stage23-results.json --report
python -B stage23-bench.py stage23-long.json --report
python -B stage23-bench.py local-main23.json
python -B stage23-bench.py local-long23.json --long
```

The replay prints times in A, B, C, D order (six, seven, FLINT, eight). The tables above group the three split depths together. To try the experimental version, choose the split explicitly and use the plan serially.

```python
import select23
name, plan = select23.prepare(matrix, bits=4096, uses=12, max_workers=4, split=7)
try:
    for x, y in pairs:
        left, right = plan(x, y)
        print(getattr(plan, "last", name))
finally:
    plan.close()
```

The four-worker dense routes are `P7x23-4` and `P8x23-4`. Use `split=8` for the latter. A different route indicates a fallback or a structured input.
