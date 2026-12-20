# Stage 20 · Selecting compact products from the vector values

The new [opt-in plan](select20.py) checks for a common offset or shared low bits in dense inputs. On the four structured distributions below, Stage 20 won **16 of 16 batches** against Stage 19. Its paired median speedups ranged from **1.881× to 2.554×**. Even with 1 in 32 entries replaced by full-width outliers it achieved 1.951×. On a fully random matrix with clustered vectors the three-call median fell from 259.52 to 111.36 ms.

There is no general doubling of dense performance. With random vectors the batch ratio was 1.008× and just two wins in four. On wide, difficult inputs at side 320 the ratio was 0.981× and one win in four. Both cases ran the same dense arithmetic as Stage 19 after an extra check. The small differences include timing noise. These results do not justify a default change.

## Matched results

[All raw timings](stage20-results.json) are in nanoseconds. The tables show medians in milliseconds and paired median ratios of baseline time divided by Stage 20 time. Ratios above one favour Stage 20. Parentheses count Stage 20 wins out of four pairs. The median of ratios can disagree with the ratio of medians, even about the winner.

| Case | Side | Bits | 19 ms | Toom-20 ms | FLINT ms | 20 ms | 19/20 | Toom-20/20 | FLINT/20 |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aligned | 256 | 4096 | 263.53 | 272.78 | 383.42 | 103.23 | 2.554 (4/4) | 2.722 (4/4) | 3.730 (4/4) |
| cluster | 256 | 4096 | 259.52 | 276.05 | 412.59 | 111.36 | 2.490 (4/4) | 2.712 (4/4) | 3.796 (4/4) |
| stride | 192 | 3072 | 99.09 | 109.34 | 151.92 | 54.56 | 1.881 (4/4) | 2.027 (4/4) | 2.798 (4/4) |
| outliers | 256 | 4096 | 258.11 | 279.86 | 413.89 | 129.73 | 1.951 (4/4) | 2.161 (4/4) | 3.151 (4/4) |
| random | 256 | 4096 | 261.11 | 273.83 | 417.29 | 258.69 | 1.008 (2/4) | 1.057 (3/4) | 1.639 (4/4) |
| heavy | 320 | 4096 | 454.55 | 473.07 | 632.36 | 446.71 | 0.981 (1/4) | 1.066 (3/4) | 1.416 (4/4) |
| switch | 256 | 4096 | 274.14 | 291.71 | 412.31 | 259.15 | 1.074 (4/4) | 1.137 (4/4) | 1.629 (4/4) |

Across this deliberately structured grid Stage 20 won 23/28 against Stage 19, 26/28 against Stage 18 Toom-20 and 28/28 against this FLINT integration. The four structured cases account for more than half the grid. The overall win counts do not estimate performance on a typical deployment.

### Cost of switching

Start combines plan construction and call one. Each remaining column pair compares the same call index on the same seed. Release is included only in the batch table.

| Case | 19 start | 20 start | Ratio | 19 second | 20 second | Ratio | 19 third | 20 third | Ratio |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aligned | 98.76 | 58.86 | 1.719 | 73.63 | 18.99 | 4.047 | 76.48 | 20.93 | 3.429 |
| cluster | 101.35 | 62.70 | 1.749 | 75.02 | 20.66 | 3.674 | 73.93 | 22.85 | 3.327 |
| stride | 42.07 | 30.52 | 1.480 | 26.04 | 9.81 | 2.676 | 26.20 | 11.76 | 2.388 |
| outliers | 101.63 | 73.47 | 1.340 | 72.76 | 24.61 | 3.016 | 74.23 | 24.77 | 3.003 |
| random | 93.85 | 102.40 | 0.920 | 74.04 | 73.15 | 1.010 | 75.29 | 69.90 | 1.093 |
| heavy | 173.62 | 172.08 | 0.976 | 126.11 | 126.76 | 0.995 | 125.88 | 127.77 | 0.951 |
| switch | 103.18 | 107.56 | 1.003 | 84.03 | 59.41 | 1.377 | 76.47 | 78.39 | 0.977 |

On the switch case the second call paid for creating a new compact matrix and the first row sums. It was still 1.377× faster on the paired median. The third call returned to the cached dense path and had a ratio of 0.977×. All four batches favoured Stage 20, but the closest was within 0.04%. The paired median batch ratio was 1.074×.

## What the selector does

[select20.py](select20.py) is an opt-in wrapper around the [Stage 19 plan](select19.py). It changes only calls that reach dense dispatch at side ≥ 192 and declared bits ≥ 3072 with the native adapters loaded. Earlier selectors and fast defaults are untouched. The decision is per vector pair, without runtime timing or training.

For each input column x, pick a candidate offset c as the median of nine evenly spaced samples. Scan **all** differences xᵢ − c. The lowest set bit in the bitwise OR of their absolute values gives a common power of two 2ˢ. Use s = 0 for a constant column. Write xᵢ = c + 2ˢ zᵢ. With a sufficiently long shared suffix, replace c by its nonnegative remainder modulo 2ˢ and take zᵢ = xᵢ >> s. Python arithmetic right shift gives the exact decomposition for negative values as well.

For each column, require every residual to fit the plan's signed storage and the total number of occupied 64-bit magnitude limbs to be ≤ floor(nC/8), where C = ceil(bits/64). A sample can miss a useful offset, but cannot authorise truncated arithmetic. In particular, subtracting opposite signed endpoints may exceed the original storage range. The selector rejects that candidate unless removing common factors has brought all residuals back into range.

* When both columns pass, compute the row sums u = A·1 on first use of a nonzero offset and retain them. Evaluate both residual products through the existing compact selector. Recover each result with **Ax = c u + 2ˢ Az** using Python integers. The two columns may use different offsets and shifts. Two constant columns skip residual multiplication entirely.
* Otherwise run the original Stage 19 dense path on the unchanged input. A plan can alternate between representations and may retain both a packed matrix and dense digit planes. Closing the plan releases both and the row sums. This is a time versus memory trade-off. Peak resident memory is unmeasured.
* To see why compact dispatch cannot recurse into the new dense decision, the signed input domain gives at most C+1 limbs per matrix entry. Both reduced columns together average at most C/8 limbs per entry. Normalized work is at most (C+1)/(8C) < 1/5 for C ≥ 48. This stays on the compact side of the inherited gate even without GMP. The one-eighth budget itself is a conservative heuristic, without a claim of optimality.

The operation is ordinary linearity and exact removal of common powers of two. No new general matrix multiplication bound follows. On the structured data a shorter **operand** makes the older limb kernel competitive. The speedup does not make the Stage 19 dense kernel itself faster. A pilot using the number of Stage 19 partitions to select Stage 18 Toom-20 did not give a consistent advantage. That rule was discarded before the timed grid.

## Cases and controls

The [benchmark](stage20-bench.py) uses the original Stage 19 stress generator for the first case. The six other cases have independently generated, full-width random signed matrix entries. The choice of route depends on the actual data, with no case names passed into the selectors.

| Case | Right-hand sides and matrix details |
|:---|:---|
| aligned | The [Stage 19 stress distribution](stage19-stress.py) with new seeds. Entries have a common high part and 128 random low bits. Only eight distinct matrix rows are repeated. |
| cluster | Each column has an independent signed full-width offset plus 128 random low bits per entry. No repeated-row shortcut. |
| stride | Each column has a common random residue plus random signed 192-bit coefficients shifted left by 2880 bits. |
| outliers | Same distribution as cluster with 1/32 of each column replaced by independent full-width signed entries. |
| random | All panel magnitudes have the advertised bit length, with independent signs and no planted common part. |
| heavy | Each of 186 nearly maximal negative balanced digits varies independently across 17 low bits. The variation spans the full column width and frustrates simple centering. |
| switch | One matrix with successive random, cluster and random pairs. Includes the cost of creating both representations. |

The reported batch includes setup, three calls returning Python integers and plan release. All decisions, residual scans, packing, row sums and reconstruction are timed. Input generation, garbage collection before setup and reference checks are outside the timer. Every method is checked against Python sums of the **original** products. There are four fresh matrices per case in four balanced orders. Each method occupies each position once and each ordered neighbour pair occurs once. Two untimed trials warm the modules. Seeds differ from pilots. This small grid does not establish significance or external validity.

All methods run with a four-worker cap. A is Stage 19. B is Stage 18 with its 20-bit Toom experiment requested. C is [native FLINT](flint17.py) with four row blocks and one internal thread per block. D is Stage 20. The host runs Windows x64, stock CPython 3.12.10, Intel family 6 model 142, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Clocks, scheduling and affinity were uncontrolled. The existing backend and ABI assumptions still apply. The baselines receive the original inputs. This measures whole implementations and does not compare alternative implementations of the same centering transform.

## Checks and reproduction

All 172,032 timed scalar outputs matched independent Python integer sums. The [Stage 20 tests](stage20-test.py) also passed 373,455 direct reconstruction checks over all eligible byte widths and 18,448 scalar output comparisons. They exercise the exact limb budget and one limb above it, signed endpoints, oversized differences, shared powers of two, constants, outliers, cancellation, one and four workers, disabled GMP, snapshot mutation, invalid input, route changes, released storage and fallback. The Stage 19 suite passed 18,567 conversions, 458 partition checks and 8,838 scalar outputs. These are finite tests on the supported ABI.

Start with the [Stage 19 prerequisites](STAGE19.md). No new DLL is required. The benchmark needs the pinned FLINT comparison. Replay needs only the Python scripts and recorded data. Use a fresh filename for a new run.

```powershell
python -B stage20-test.py
python -B stage19-test.py
python -B stage20-bench.py stage20-results.json --report
python -B stage20-bench.py local-main20.json
```

```python
import select20
name, plan = select20.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    left, right = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

Call each plan serially. The measured routes were R-L4 for reduced columns and T22-4 for wide columns. Unavailable Stage 19 adapters delegate to the existing fallback chain.
