# Stage 9 · Earlier product savings from repeated labels

[Calculation and restricted lower bound](STAGE9-MATH.md) · [Python implementation](multiset_groups.py) · [Exact checks](stage9-check.py) · [Timing script](stage9-bench.py) · [Raw trials](stage9-results.json)

**Decision.** Keep the fast defaults. Stage 9 reduces the number of bilinear products in exact two-column multiplication. It does not establish a general speedup. It uses the same leading coefficient of 7/6 as Stage 8.

## What moved the threshold?

The target is strictly fewer than 5n²/4 products including corrections. Stage 8 pairs distinct vertices. Stage 9 allows a vertex to appear twice, so diagonal and overlapping entries can share the same rule as disjoint ones. We count each directed matrix entry once, but retain repeated positions in group sums and output updates. An anchor vertex lets us correct both channels without division.

| Schedule | First win | Last miss | Wins at every side from |
|---|---:|---:|---:|
| Stage 8 edge ordering | 2,014 | 2,182 | 2,183 |
| Stage 9 repeated labels | 1,592 | 1,741 | 1,742 |
| Reduction in side | 20.95% | | 20.20% |

Only four sides of the first improvement come from stopping before the complete layer at 1,596. The main gain comes from changing the labels and the corrections. The accompanying argument rules out a first win before 2,014 for **any** simple graph using the Stage 8 schedule, including incomplete families. It leaves other algorithms unrestricted.

| Side | Stage 8 products | Stage 9 products | Saved |
|---:|---:|---:|---:|
| 128 | 24,576 | 24,172 | 404 |
| 256 | 91,800 | 90,662 | 1,138 |
| 432 | 251,093 | 247,552 | 3,541 |
| 1,592 | 3,195,108 | 3,167,666 | 27,442 |
| 1,742 | 3,823,513 | 3,793,037 | 30,476 |
| 2,014 | 5,070,079 | 5,030,554 | 39,525 |

At 1,592 the target is 3,168,080. We clear it by 414 products, saving 0.86% against Stage 8 at that side. The 20.95% figure measures where the crossing occurs. The same-size count beats Stage 8 at every side from 57 onward.

## Measurements

Windows, CPython 3.12.10, Intel family 6 model 142. Signed full-width integer inputs, two independent seeds per case with case order reversed. Each seed uses one matrix and new vectors per round. Each method runs once per round. Four balanced orders include Stage 7 where the shape fits the earlier comparison, and six orders compare the other three methods at 1,592. Each output was checked against two independent row dot products. Setup is repeated per round. Collection is disabled while timing. The prepared measurement excludes plan setup and release. The one-use measurement includes both. Input generation and checking are outside both.

The table shows the median paired **Stage 9 time divided by baseline time** in each seed. Each cell gives **prepared / one use**. Below 1 is faster.

| Side | Bits | Seed | Direct | Stage 7 | Stage 8 |
|---:|---:|---:|---:|---:|---:|
| 128 | 64 | 91520 | 3.045/9.208 | 1.199/1.144 | 1.626/1.710 |
| 256 | 2048 | 93760 | 0.733/0.918 | 0.993/1.124 | 0.978/1.047 |
| 256 | 4096 | 95808 | 0.764/0.859 | 1.005/1.043 | 1.026/1.050 |
| 432 | 2048 | 94112 | 0.752/0.938 | 0.980/1.057 | 1.017/1.028 |
| 1592 | 16 | 94400 | 2.518/6.456 | — | 1.031/0.906 |
| 1592 | 16 | 94401 | 2.393/6.612 | — | 1.125/1.047 |
| 432 | 2048 | 94113 | 0.764/0.923 | 1.010/1.080 | 0.968/0.968 |
| 256 | 4096 | 95809 | 0.750/0.847 | 0.980/1.025 | 1.028/1.039 |
| 256 | 2048 | 93761 | 0.818/0.960 | 0.969/1.036 | 1.020/1.055 |
| 128 | 64 | 91521 | 3.776/9.931 | 1.812/1.680 | 2.157/1.727 |

Stage 9 beat direct on all six large-integer seed medians, saving 18.2–26.7% prepared and 4.0–15.3% including setup and release. Against Stage 8 it won two of those six prepared comparisons. Against Stage 7 it lost all six one-use comparisons. At side 1,592 it took 3.1% and 12.5% longer prepared than Stage 8.

These are local exploratory timings. Other verification jobs ran during parts of the experiment. Small differences can be noise. The large-side timing used short integers to test the actual circuit at the first crossing. There are no new FP64, GPU or native kernel measurements.

## Reproduce

From the project directory, using only the Python standard library, run

```powershell
python -B stage9-check.py
python -B stage9-bench.py stage9-results.json --report
```

The checker expands ordered monomials and instruments the product count for 47 shapes. It reuses the plans on 94 noncommuting input pairs, enumerates 971,635 distinct four-multisets through side 2,346, compares both formulas to side 4,096, and checks the finite parts of the simple-graph lower bound. The infinite tails use the written arguments. There is no proof assistant or independent referee verification.

To generate fresh data, choose an unused filename. Each completed case is saved with all three timing components. Only per-case ratios are printed.

```powershell
python -B stage9-bench.py stage9-local.json
```
