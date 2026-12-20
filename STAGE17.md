# Stage 17 · Exact two-column products against in-process FLINT

[Selector](select17.py) · [Native code](exact17.c) · [FLINT control](flint17.py) · [Previous study](STAGE16.md)

**Decision** — Use the opt-in split loop for dense matrices dominated by short integers. The new candidate won all 12 mixed/mixed three-use batches against Stage 16 and eight of those 12 against native FLINT. Its large full-width result regressed against Stage 16. The shipped selector keeps the Stage 16 dense calculation for digit matrices at or above 32 MiB. The cutoff is a conservative heuristic chosen after the first run. The original selectors and all defaults remain unchanged.

## Matched experiment

[Reproduction and replay](stage17-bench.py) · [Candidate measurements](stage17-results.json) · [Large dense retest](stage17-dense.json)

A is Stage 16, B calls FLINT 3.6.0 directly, C is Stage 17. The FLINT control uses four persistent native matrix blocks within one Python process. Each call passes disjoint output rows to the exported fmpz_mat_mul, with one internal FLINT thread checked in each worker. There is no process-to-process transfer. The candidate and control share the Windows worker launcher, Python integer scan, signed result format and Python result conversion. FLINT uses its own internal matrix form and receives a freshly converted panel. It reuses the panel and output allocations. The old Stage 16 measurements include its original scheduler and conversion.

A warm-up on small inputs precedes the measured batches. Each starts from the same Python inputs with no plan. Each includes selection where applicable, matrix preparation, three different pairs, output conversion, close and disposal. B imports its matrix during setup. C and A do some setup on their first call. Timed outputs were checked after the clock against Python integer sums. The four primary shapes each use six fresh independent matrix seeds with all six method orders. Other shapes have two seeds in opposite orders. Signs are random. Full uses the advertised magnitude width throughout. Mixed, quarter and half use ceil(n/16), ceil(n/4) and ceil(n/2) full-width entries per row or column respectively. The rest have exactly 32 significant bits. Every row and column is shuffled separately. There are no zeros in these benchmarks.

### Original three-call candidate including the regression

Each time is a separate median. Ratios are medians of earlier time divided by Stage 17 time **on each matched trial**, with Stage 17 wins in parentheses. Above one favours Stage 17. The candidate deliberately bypasses the later 32 MiB guard for reproducibility.

| Side | Bits | Matrix / vectors | Path | Stage 16 ms | Native FLINT ms | Stage 17 ms | 16/17 | FLINT/17 |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / Mixed | S4 | 10.96 | 6.85 | 5.78 | 1.785 (6/6) | 1.122 (4/6) |
| 200 | 1024 | Full / Full | D14 | 33.63 | 50.87 | 30.76 | 1.091 (6/6) | 1.638 (6/6) |
| 256 | 4096 | Mixed / Mixed | S4 | 23.59 | 19.77 | 16.77 | 1.386 (6/6) | 1.229 (4/6) |
| 256 | 4096 | Full / Full | D14 | 423.35 | 618.84 | 423.21 | 0.938 (1/6) | 1.457 (6/6) |
| 200 | 1024 | Mixed / Full | M4 | 16.04 | 13.20 | 12.54 | 1.277 (2/2) | 1.058 (2/2) |
| 200 | 1024 | Full / Mixed | M4 | 22.70 | 22.81 | 19.46 | 1.161 (2/2) | 1.184 (2/2) |
| 256 | 4096 | Mixed / Full | M4 | 62.91 | 57.50 | 57.38 | 1.098 (2/2) | 1.002 (2/2) |
| 256 | 4096 | Full / Mixed | M4 | 97.07 | 102.19 | 87.65 | 1.111 (2/2) | 1.163 (2/2) |
| 160 | 1536 | Quarter / Quarter | M4 | 13.29 | 9.92 | 10.66 | 1.245 (2/2) | 0.930 (0/2) |
| 160 | 1536 | Half / Half | M4 | 24.42 | 25.07 | 22.08 | 1.121 (2/2) | 1.133 (2/2) |

The candidate won 31/36 versus Stage 16 and 30/36 versus FLINT. All five Stage 16 losses were at 256 full. Small differences on two seeds are inconclusive. Native FLINT won both quarter-width batches, and also won two of six mixed batches at each primary size.

### Calls two and three from those same batches

| Side | Bits | Matrix / vectors | Path | Stage 16 ms | Native FLINT ms | Stage 17 ms | 16/17 | FLINT/17 |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / Mixed | S4 | 1.861 | 0.854 | 0.656 | 2.711 (12/12) | 1.484 (12/12) |
| 200 | 1024 | Full / Full | D14 | 7.429 | 11.970 | 6.487 | 1.140 (12/12) | 1.987 (12/12) |
| 256 | 4096 | Mixed / Mixed | S4 | 4.048 | 3.294 | 2.976 | 1.503 (12/12) | 1.122 (11/12) |
| 256 | 4096 | Full / Full | D14 | 118.017 | 178.041 | 125.098 | 0.910 (2/12) | 1.429 (12/12) |
| 200 | 1024 | Mixed / Full | M4 | 3.645 | 2.538 | 2.902 | 1.348 (4/4) | 0.880 (0/4) |
| 200 | 1024 | Full / Mixed | M4 | 3.715 | 3.157 | 3.009 | 1.263 (4/4) | 1.060 (4/4) |
| 256 | 4096 | Mixed / Full | M4 | 18.797 | 16.381 | 17.555 | 1.062 (4/4) | 0.961 (1/4) |
| 256 | 4096 | Full / Mixed | M4 | 17.778 | 17.093 | 15.777 | 1.037 (4/4) | 1.158 (3/4) |
| 160 | 1536 | Quarter / Quarter | M4 | 2.891 | 1.852 | 2.252 | 1.233 (4/4) | 0.841 (0/4) |
| 160 | 1536 | Half / Half | M4 | 5.842 | 5.380 | 5.416 | 1.088 (3/4) | 0.974 (1/4) |

These repeated pairs are correlated by matrix. The candidate won 47/48 later primary calls against FLINT, but only 9/24 secondary calls. With just one mixed operand or an intermediate width the previous compact GMP path often loses to FLINT. The new short-integer loop does not handle every distribution.

## Retest after the large dense loss

The new scheduler lost five of six three-use comparisons against Stage 16 on the 47 MiB digit matrix at side 256 and 4,096 bits. Keep the inherited dense execution path above the guard. Six new seeds, all six orders, same measurement procedure.

| Side | Bits | Matrix / vectors | Path | Stage 16 ms | Native FLINT ms | Stage 17 ms | 16/17 | FLINT/17 |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 256 | 4096 | Full / Full | legacy-D14 | 381.47 | 540.39 | 378.85 | 1.003 (3/6) | 1.400 (6/6) |

The 3/6 split and 1.003 ratio are consistent with parity. Calls two and three had medians of 109.393 ms for Stage 16, 159.335 ms for FLINT and 107.551 ms for the guarded route. Those measurements do not establish that 32 MiB is the best boundary. The other tested shapes fall below the guard or use compact arithmetic.

## Separating arithmetic from Python overhead

[Packed comparison](stage17-packed.py) · [Timings](stage17-packed.json)

Both operands are already converted to the respective formats. The clock includes four-way dispatch, multiplication and writing fixed-width signed output buffers. FLINT's conversion from fmpz into that common buffer is included. No Python result decoding or matrix/panel packing is timed. L is Stage 16 compact arithmetic under the same native scheduler as the Stage 17 split loop S and FLINT F. One warm-up, then all six method orders on three new matrices per shape. The three pairs on each matrix are reused twice. Every result was checked with Python.

| Mixed case | L ms | S ms | F ms | L/S | F/S |
|:---|---:|---:|---:|---:|---:|
| 200 × 1024 bits | 0.614 | 0.317 | 0.540 | 1.942 (18/18) | 1.728 (18/18) |
| 256 × 4096 bits | 1.966 | 1.507 | 1.904 | 1.304 (17/18) | 1.240 (17/18) |

The common scheduler isolates the gain over the earlier compact loop. The FLINT figure is for the complete native operation through signed export. A caller retaining fmpz results could do better. No claim about fastest standalone multiplication follows.

## Construction and limits

* **S** classifies each operand into entries of magnitude strictly below 2⁵⁸ and a list of indices of the rest. The dense short array holds zero at each exception. Compute two signed short dot products at once. Then add every long matrix entry times the corresponding panel entries. Finally add nonzero short matrix entries at long panel indices. The three classes are disjoint and cover every nonzero product. A zero at an exception prevents double counting. This changes execution cost and leaves the mathematical product schedule intact.
* With n ≤ 512 each signed short sum has magnitude strictly below 2¹²⁵. Converting its magnitude to two 64-bit words is exact. Separate positive and negative totals use the [Stage 15 bound](STAGE15.md) of 2L+1 limbs, where L holds the rounded input width. The largest scratch product needs 2L. The final subtraction writes a two's-complement answer. M retains the previous GMP addmul calculation. Its reused output buffer is zeroed before export, including after a change of route. L and V remain available for small sides or unavailable GMP.
* The selector uses Stage 16's width heuristic. S replaces L when GMP's low-level functions are present and the side is at least 64. It needs one extra signed 64-bit slot and one 32-bit index slot per matrix entry plus a per-row count. Its gain depends on the fraction of exceptions. Correlated heavy positions can cost more than the product of mean limb lengths predicts. D keeps the [Stage 16 digit bounds](STAGE16.md) and changes scratch reuse and scheduling only below the guard.
* The native dispatcher submits at most three blocks to the Windows thread pool and runs one on the caller. It joins before returning and executes a block inline if work creation fails. Only disjoint rows and scratch are written. Stage 16's preparation pool may remain idle during these calls. Four is a cap on active row jobs, not guaranteed occupancy.
* The stock CPython 3.12 guard is mandatory. With the GIL held, large word-aligned outputs use fresh unpublished multi-digit integers from the [pinned CPython implementation](https://github.com/python/cpython/blob/v3.12.10/Objects/longobject.c). Magnitudes are decoded into at most ceil(1048·8/30) = 280 base-2³⁰ digits with high zeros removed. Small, unaligned or unsupported outputs go through the byte-array constructor. The private layout is a portability constraint. This is not stable-ABI code.
* Only the benchmark loads the pinned [FLINT 3.6.0 ABI](https://github.com/flintlib/flint/blob/v3.6.0/src/fmpz_types.h) and [integer conversion functions](https://github.com/flintlib/flint/blob/v3.6.0/src/fmpz.h). The bridge checks the DLL digest, dimensions, stride and thread setting and leaves ownership of native matrices with that DLL. Use a fresh process with one internal FLINT thread.

## Verification and reproduction

The [selector suite](stage17-test.py) passed 32,254 scalar output comparisons across all 513 signed storage widths, both digit depths, signed endpoints, input mutation, invalid inputs, missing backends and route changes. The [bridge suite](stage17-bridge-test.py) passed 34,032 end-to-end comparisons across both implementations and 3,428 conversion checks, including values near word and digit boundaries. It exercises one and four workers, transitions to zero, overlapping long entries and the 58-bit cutoff. The original Stage 16 suite also passed. These tests do not formally verify native code or ABI assumptions.

Use the [Stage 16 prerequisites](STAGE16.md) and the pinned Stage 13 python-flint wheel. The benchmark host was Windows x64, CPython 3.12.10, Intel family 6 model 142, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Results are exploratory on one machine with uncontrolled clocks and affinity. Peak memory and sustained service behaviour remain unmeasured. In one pilot the first load and setup after compiling the new DLL took 963 ms. The measured batches use warmed modules and exclude that cost.

```powershell
python -B build17.py
python -B stage17-test.py
python -B stage17-bridge-test.py
python -B stage17-bench.py stage17-results.json --report
python -B stage17-bench.py stage17-dense.json --report
python -B stage17-packed.py stage17-packed.json --report
python -B stage17-bench.py local-candidate.json
python -B stage17-bench.py local-dense.json --dense
python -B stage17-packed.py local-packed.json
```

The normal selector applies the large dense guard. The main benchmark deliberately reconstructs the original candidate. Use the dense retest command for the guarded route. Each script refuses to overwrite an existing timing file.

```python
import select17
name, plan = select17.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    left, right = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

Make serial calls per plan and close it after use. Without the Stage 17 adapter the wrapper delegates to Stage 16.
