# Stage 13 · Faster preparation and FLINT comparisons

[Native adapter](exact13.c) · [Wrapper](exact13.py) · [Selector](select13.py) · [Training](stage13-train.json) · [Holdout](stage13-hold.json) · [FLINT audit](stage13-audit.json) · [Live calls](stage13-live.json)

**Decision.** The largest consistent gain is in constructing a compact integer plan. The median ratio of Stage 12 to Stage 13 setup time was 5.69× across 14 holdout cases at one split and four workers. The new setup won 12 of 14 and lost twice at side 48. The measured apply kernels are unchanged. Existing defaults remain in place.

The [Stage 14 replay](STAGE14.md) corrected the setup median and two three-use rows below. Original timing files are unchanged.

## FLINT with both operands ready

In this [separate audit](stage13-audit.py), FLINT gets the matrix and both columns in fmpz_mat form before the clock starts. Only its matrix multiplication is timed. Our one-split plan already has the matrix, but still packs both Python vectors and returns Python integers on the clock. Four new pairs per shape, one fresh signed matrix per shape. The first method alternates in ABBA order. Worker budgets rotate. Python dot products check each result. Speedup is the median of paired FLINT / Stage 13 ratios. Both time columns show separate medians.

| Side | Bits | Worker budget | FLINT ms | Stage 13 ms | Speedup | Wins |
|---:|---:|---:|---:|---:|---:|---:|
| 200 | 1,024 | 1 | 26.81 | 15.25 | 1.747× | 3/4 |
| 200 | 1,024 | 4 | 24.34 | 6.99 | 3.498× | 4/4 |
| 256 | 4,096 | 1 | 421.15 | 326.37 | 1.317× | 4/4 |
| 256 | 4,096 | 4 | 424.44 | 118.06 | 3.567× | 4/4 |

The lone loss was the first single-worker call at side 200. FLINT's requested thread setting was checked. It does not guarantee parallel execution of a particular skinny multiply. The four-worker results include differences in parallelism. This comparison is limited to this FLINT routine, build, CPU and input distribution. There is no claim of fastest implementation or new arithmetic complexity.

## Automatic selection

[select13.py](select13.py) reads the frozen calibration file once. For each request it takes the nearest measured shape by squared distance in log side and log bit width. Per seed it estimates setup + first call + release + (uses − 1) times the median of the two later calls. It picks the least expensive median estimate across seeds. D14 means depth one with four workers, D21 means depth two with one worker. G1 and G4 are the Stage 12 GMP plans. The selector considers one or four workers within the user cap. FLINT is an external control because its Python thread setting is process-wide.

[Training](stage13-bench.py) used six shapes and two seeds per shape. The policy was fixed before the 14 holdout runs. Six of the seven holdout shapes were new. Side 256 at 4,096 bits reused a training shape with fresh seeds. Each run built one plan per method, applied three fresh pairs, then released the plan. Methods rotate by shape, reversing order with the second seed. The first pair has an independent Python reference. Every pair must agree across all nine methods. Measurements include Python conversions, exclude module loading, and follow a small warm-up. Raw nanoseconds are ordered as build, three calls, release.

[Replay](stage13-score.py) uses the actual timing records for the chosen method and excludes the cost of selecting it. One use counts setup, first application and release, with release measured after call three. Three uses sum all five slots. The selector chose the fastest eligible method in 8/14 one-use and 12/14 three-use cases. It beat both FLINT budgets and the original Stage 12 four-worker one-split plan in 14/14 and 13/14 cases respectively. Worst elapsed time relative to the best eligible method was 1.143× for one use and 3.357× for three.

| Side | Bits | Seed | Pick 1 | Pick 3 | Stage 12 setup ms | Stage 13 setup ms | FLINT / pick 1 | FLINT / pick 3 |
|---:|---:|---:|---|---|---:|---:|---:|---:|
| 48 | 256 | 138352 | D11 | D11 | 1.03 | 1.47 | 3.22 | 2.63 |
| 96 | 1024 | 139216 | D24 | D14 | 9.78 | 3.69 | 2.66 | 0.81 |
| 200 | 1024 | 139424 | D14 | D14 | 72.83 | 12.01 | 4.78 | 4.52 |
| 320 | 1024 | 139664 | D14 | D14 | 172.31 | 22.88 | 6.27 | 5.32 |
| 192 | 2048 | 140432 | D24 | D24 | 87.81 | 15.91 | 3.10 | 3.06 |
| 200 | 4096 | 142496 | D24 | D14 | 170.76 | 27.01 | 3.41 | 3.50 |
| 256 | 4096 | 142608 | D24 | D14 | 251.42 | 41.36 | 3.25 | 3.18 |
| 256 | 4096 | 142609 | D24 | D14 | 241.60 | 37.39 | 3.51 | 3.44 |
| 200 | 4096 | 142497 | D24 | D14 | 208.01 | 31.67 | 2.79 | 2.79 |
| 192 | 2048 | 140433 | D24 | D24 | 65.15 | 14.77 | 2.74 | 3.08 |
| 320 | 1024 | 139665 | D14 | D14 | 127.17 | 21.67 | 4.35 | 4.20 |
| 200 | 1024 | 139425 | D14 | D14 | 40.26 | 7.92 | 4.87 | 4.35 |
| 96 | 1024 | 139217 | D24 | D14 | 8.50 | 2.89 | 2.31 | 2.73 |
| 48 | 256 | 138353 | D11 | D11 | 1.09 | 1.42 | 3.48 | 2.70 |

The setup columns compare the same one-split four-worker configuration. Each FLINT ratio uses its better measured time from the one- and four-thread budgets for that workload. Ratios above one favour the selection.

### Live retest of the worst miss

At side 96 on seed 139216 the chosen D14 plan had a 41.06 ms first call followed by 2.81 and 3.16 ms. A [live audit](stage13-live.py) measured actual selection, build, three applications and release on eight more matrices. The first auto batch ran first in the process after imports, taking 110.16 ms versus 27.18 ms for Stage 12 and 44.28 ms for the faster FLINT budget. The subsequent seven auto batches took 9.72–12.38 ms and beat both controls. The median ratios over all eight were 1.645× versus Stage 12 and 2.443× versus FLINT. The first call includes cold profile and runtime setup. This test cannot isolate the reason for either slow sample. The original losses remain in the results.

## Why preparation improved

Stage 12 serialises every Python integer into signed bytes and then transposes the digits. The new adapter snapshots immutable tuple rows and pins them while workers read the magnitude digits of exact built-in integers. The Python API is called only with the GIL held. Each worker reads disjoint entries and writes into the same compact layout used by Stage 12. This avoids an intermediate byte matrix and parallelises setup. A temporary pointer table costs eight bytes per entry on x64, plus tuple references. Peak process memory was not measured.

For each base B chunk of the magnitude, let v be its signed value plus incoming carry. The next carry is floor((v+B/2)/B). Subtracting B times this carry leaves a digit in [−B/2, B/2). The terms telescope back to the signed integer. The worker checks the asymmetric signed input bounds and requires zero remaining carry and magnitude. See the [Stage 12 precision argument](STAGE12.md) for multiplication and recombination.

**Compatibility.** The adapter relies on the private stock Windows x64 CPython 3.12 integer layout, 30-bit magnitude digits, 24-byte base size and four-byte items. Use the provided wrapper only. Unsupported interpreter checks or an absent adapter DLL select Stage 12 preparation. The timing model is specific to the fast environment. The [test](stage13-test.py) covered 2,076 exact outputs, 1,033 invalid inputs and 30 selector constraints, including all 513 signed byte widths, both split depths, matrix mutation after preparation and a forced fallback.

## Reproduce

Windows x64, CPython 3.12.10, Intel family 6 model 142, Zig 0.14.1, sequential LP64 oneMKL 2026.3.0, GNU MP 6.3.0, python-flint 0.9.0 with FLINT 3.6.0. Use the [Stage 12 dependencies](STAGE12.md). Install the pinned wheel into the project directory for comparisons. FLINT is optional for the selector.

```powershell
python -B build11.py
python -B build12.py
python -B build13.py
python -m pip install --only-binary=:all: --no-deps --require-hashes -r flint13.txt --target blas-deps/stage13/vendor
python -B stage13-test.py
python -B stage13-bench.py stage13-train.json --report
python -B stage13-bench.py stage13-hold.json --hold --report
python -B stage13-score.py
python -B stage13-audit.py stage13-audit.json --report
python -B stage13-live.py stage13-live.json --report
```

To retime, give each benchmark a fresh output filename and omit --report. Retain --hold for holdout inputs. The shipped selector and scorer use the named snapshots. New outputs do not replace them automatically. Timings are exploratory on one machine without fixed clocks or core pinning.

```python
from select13 import prepare
method, plan = prepare([[2, -1], [3, 4]], bits=1024, uses=3, max_workers=4)
try:
    assert plan([5, 6], [-2, 1]) == ([4, 39], [-5, -2])
finally:
    plan.close()
```
