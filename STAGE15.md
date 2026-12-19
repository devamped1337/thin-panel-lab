# Stage 15 · Width-aware exact two-column plans

[Selector](select15.py) · [Native kernel](exact15.c) · [Tests](stage15-test.py) · [Stage 14 review](STAGE14.md)

**Decision** — Use the new opt-in path when many integer entries are short relative to the declared width. Keep Stage 13 for known full-width workloads. Every existing entry point, default and calibration remains unchanged.

## Three calls from Python, including selection and setup

[Benchmark](stage15-bench.py) · [Fresh timings](stage15-hold.json)

A is the original Stage 13 selector. B is Stage 15. F is ordinary python-flint with four threads requested. G is the Stage 12 four-worker GMP plan. All get the same Python matrix and three pairs of Python vectors. Each total includes selection when applicable, preparation, all three calls, Python outputs and plan release. Only one method is prepared at a time. Results remain alive through teardown, then are compared with Python integer sums. Runtime imports and small warm-ups precede measurements. In particular, the time to pack a lazy plan appears in its first call.

Full means all magnitudes have exactly the declared bit length. Mixed means ceil(n/16) entries per row or column have that length. The rest have 32 bits. The two intermediate cases use every fourth or second entry instead. Positions are shuffled separately and signs are random. No zeros. Cells show separate median totals in milliseconds over **two** fresh matrices per case. Ratios use the median of the two paired A/B times. Four method orders rotate across cases. The second pass reverses case and method order with new seeds.

| Side | Bits | Matrix / columns | Path | A ms | B ms | F ms | G ms | A/B |
|---:|---:|:---|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Mixed / mixed | V4 | 47.95 | 9.25 | 22.65 | 50.27 | 5.49 |
| 200 | 1024 | Full / full | D14 | 30.52 | 34.11 | 136.66 | 79.60 | 0.90 |
| 200 | 1024 | Mixed / full | M4 | 30.10 | 13.83 | 28.88 | 45.48 | 2.19 |
| 200 | 1024 | Full / mixed | M4 | 33.54 | 18.38 | 76.37 | 58.04 | 1.82 |
| 256 | 4096 | Mixed / mixed | V4 | 402.91 | 26.70 | 57.69 | 170.81 | 15.23 |
| 256 | 4096 | Full / full | D14 | 425.12 | 449.47 | 1346.10 | 642.36 | 0.95 |
| 256 | 4096 | Mixed / full | M4 | 475.09 | 68.02 | 174.44 | 224.60 | 6.97 |
| 256 | 4096 | Full / mixed | M4 | 414.86 | 96.12 | 300.42 | 270.69 | 4.35 |
| 160 | 1536 | Quarter / quarter | M4 | 43.27 | 14.89 | 31.33 | 40.01 | 2.92 |
| 160 | 1536 | Half / half | M4 | 39.82 | 24.24 | 57.52 | 49.16 | 1.65 |

B won all 16 mixed or intermediate trials against A and lost all four full-width trials against A. It beat F and G in all 20 totals. The full-width route repeats some snapshot and validation work and retains the original arithmetic. Clock variation also matters. At 200 mixed the two A totals were 67.3 and 28.6 ms, so the 5.49 ratio is especially noisy. At 256 mixed the last two G calls pooled across seeds had median 5.88 ms versus 6.28 ms for B. A long-lived plan can reverse a short-batch ranking.

A pilot on other seeds motivated borrowing packed operands for GMP after the native schoolbook loop lost warm time on one-sided workloads. The above measurements use fresh seeds on the same shapes and distributions. They test repeatability on one host. They do not validate universal crossover points.

## Warm calls with explicit parallelism

[Parallel harness](stage15-parallel.py) · [Raw times](stage15-parallel.json)

P reuses the [Stage 14 workers](stage14-race.py), four persistent processes with one FLINT thread each and disjoint row blocks. The matrix is prepared on both sides and one untimed pair warms both paths. Each of two new matrices per case gets four measured pairs in ABBA order of which method starts. B and P include conversion from and to Python values. P also includes communication. Pmax measures just the longest child multiply per pair, excluding conversion, IPC and start skew. It cannot be treated as the latency of a native four-thread implementation.

| Side | Bits | Input | B ms | P ms | Pmax ms | Median paired P/B | B wins |
|---:|---:|:---|---:|---:|---:|---:|---:|
| 200 | 1024 | Full | 8.162 | 14.080 | 10.661 | 1.716 | 8/8 |
| 256 | 4096 | Full | 120.573 | 159.641 | 149.482 | 1.353 | 8/8 |
| 200 | 1024 | Mixed | 1.762 | 2.282 | 0.450 | 1.321 | 8/8 |
| 256 | 4096 | Mixed | 5.873 | 5.824 | 1.791 | 1.001 | 4/8 |

At 256 mixed call this a tie. Both mixed Pmax medians are much lower than B. An efficient native parallel FLINT integration remains a serious competitor. The original Stage 14 ratios of 0.349 and 0.057 used different seeds and a fixed digit plan. Use the matched A/B experiment above for direct before/after gains.

## Dispatch and arithmetic

The matrix is copied to immutable tuple rows and all actual magnitude lengths are counted once. Each application rechecks the two columns. Let C be ceil(bits/64). The work proxy is the product of the mean limb counts of matrix and panel, divided by C². It ignores correlations between matrix columns and vector entries. Thresholds are heuristics.

* **M** uses the existing GMP addmul loop on borrowed read-only packed operands when C ≥ 16, the proxy lies in [0.04, 1/3] and GMP is enabled and available. The descriptors have zero allocation, signed size and a pointer into a pinned magnitude buffer. Zero has a separate readable zero limb. Only GMP-owned temporaries are cleared.
* **V** uses variable-length schoolbook multiplication when M is unavailable or outside its band and the proxy is at most 0.20. It skips zero operands. Each nonzero magnitude uses exactly its significant 64-bit limbs.
* Otherwise delegate to Stage 13. The first request for a route builds its matrix representation. V and M share storage. Switching to the original path can retain two plans plus the pinned Python matrix until close. Peak memory is unmeasured. A worker cap below four selects one worker, otherwise at most four, bounded by the side.

For radix R = 2⁶⁴ the V inner step adds a product, previous limb and carry. Its maximum is (R−1)² + 2(R−1) = R²−1, which fits unsigned 128 bits. Positive and negative partial sums accumulate separately. With L limbs per signed storage slot rounded up, each sum is below 512·R^(2L). A stride of 2L+1 limbs has ample signed room. The final subtraction propagates a borrow per limb and Python decodes the resulting little-endian two's complement bytes. The rounded signed byte domain and asymmetric minimum match Stage 13.

The native suite passed 26,562 scalar comparisons across all 513 storage widths, signed endpoints, alternating signs, zero entries, long carries, matrix mutation and changes of route on one plan. It also checked invalid inputs, worker caps, missing GMP and fallback. The Stage 13 suite passed again. Timed results were checked independently with Python integers. These tests provide empirical evidence and do not verify the ABI or generated machine code formally.

## Usage and reproduction

Use the [Stage 13 prerequisites](STAGE13.md) including earlier DLLs. This run used Windows x64, CPython 3.12.10, Intel family 6 model 142, Zig 0.14.1, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Affinity and clocks were uncontrolled. The compact path shares the private CPython layout guard and Stage 12 GMP ABI. Use exact built-in integers and serial calls on each plan. Missing Stage 15 DLL or unsupported Stage 13 adapter selects the old interface. The native tests and comparisons require GMP. The two reports can be replayed using only Python from the repository root.

```python
import select15
name, plan = select15.prepare(matrix, bits=4096, uses=3, max_workers=4)
try:
    left, right = plan(x, y)
    print(getattr(plan, "last", name))
finally:
    plan.close()
```

```powershell
python -B stage15-bench.py stage15-hold.json --report
python -B stage15-parallel.py stage15-parallel.json --report
python -B build15.py
python -B stage15-test.py
python -B stage13-test.py
python -B stage15-bench.py local-hold.json
python -B stage15-parallel.py local-parallel.json
```
