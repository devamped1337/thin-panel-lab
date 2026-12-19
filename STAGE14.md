# Stage 14 · What survives adversarial review?

Reviewed [Stage 13 at 8d436f9](https://github.com/devamped1337/thin-panel-lab/tree/8d436f90a0fffe456b0296a0a272412314766e5a). No change to arithmetic, defaults, calibration or dispatch.

**Verdict** — There is a defensible engineering result for repeatedly multiplying a fixed, dense, full-width integer matrix by two changing columns on this machine. A different distribution with the same maximum width reverses the result. Keep the plan opt-in. Treat the Stage 9 circuit as a separate mathematical contribution requiring further priority review.

## Corrections to the saved record

[Offline replay](stage14-replay.py) uses the standard library and reconstructs the decisions directly from the calibration. At one use, sum build, first call and release. At three uses, sum all five slots. For exactly two training seeds, minimizing the sum gives the same ordering as minimizing the median. The script checks both tables in [Stage 13](STAGE13.md) against the original JSON.

* Across 14 matched old/D14 setup ratios the central values are 5.517698 and 5.868480. Their mean is **5.693089×**, previously reported as 5.97×. The median of the individual percentage reductions is **82.42%**. Both setup losses were at side 48.
* At 192 × 192 and 2,048 bits the three-use pick was **D24** on both seeds, previously printed as D14. The faster FLINT budget divided by the pick gives 3.058293× on seed 140432 (3.06× replaces 2.97×) and 3.083175× on 140433 (still 3.08×).
* The holdout totals stand. The selector picked the fastest eligible plan in 8/14 one-use and 12/14 three-use cases. Worst time relative to the best plan was 1.143× and 3.357×. It beat the better FLINT budget in 14/14 and 13/14, respectively, with identical win counts against Stage 12. Replay excludes selection time, one-use release was measured after three calls, and one shape overlaps training. The eight live runs retain their cold first loss to both controls.
* The original prepared FLINT comparison reproduces **15/16** wins, including 3/4 at side 200 on one worker. It timed only the FLINT multiply and used one matrix per shape. A requested thread count does not establish actual parallel occupancy.

## Fresh challenge

[Harness](stage14-race.py) · [Forward timings](stage14-results.json) · [Reverse timings](stage14-repeat.json)

D is Stage 13 depth one with four workers. F is python-flint with four threads requested. P uses four persistent Python processes, each with one FLINT thread and a disjoint quarter of the matrix rows. G is the four-worker GMP addmul plan. All start with a prepared matrix and Python integer columns and finish with Python lists. Timings include panel conversion, result conversion and P's communication. They exclude process launch, matrix setup, warm-up, reference calculation and teardown. P forces a row partition, with no guarantee of simultaneous scheduling. It is a Python control with IPC overhead. An in-process native parallel FLINT implementation could do better.

Each cell uses two independently seeded matrices, each with a warm-up and four fresh measured vector pairs. The second pass reverses case order with new seeds. Within each quartet every method occupies every position once and each directed adjacency occurs once. Every timed and warm-up output was checked against Python integer sums. The full distribution uses independent signs and exact advertised magnitude width. Mixed uses the same maximum in **ceil(n/16)** randomly placed entries of every row and vector. All other entries have 32 significant bits. Neither distribution has zeros.

Times are separate medians in milliseconds. Ratios are medians of eight paired control/D times, with D wins in parentheses. Above one favours D. Repeated vectors on the same matrix are correlated.

| Side | Bits | Input | D ms | F ms | P ms | G ms | F/D | P/D | G/D |
|---:|---:|:---|---:|---:|---:|---:|---:|---:|---:|
| 200 | 1024 | Full | 8.24 | 41.46 | 15.19 | 13.57 | 4.827 (8) | 1.874 (8) | 1.660 (8) |
| 256 | 4096 | Full | 144.20 | 504.51 | 179.55 | 155.20 | 3.487 (8) | 1.260 (8) | 1.187 (7) |
| 200 | 1024 | Mixed | 9.20 | 2.74 | 3.13 | 3.60 | 0.303 (0) | 0.349 (0) | 0.385 (0) |
| 256 | 4096 | Mixed | 151.90 | 11.02 | 8.22 | 9.04 | 0.071 (0) | 0.057 (0) | 0.062 (0) |

**Parallelism matters.** The apparent full-width advantage shrinks substantially with explicit FLINT parallelism. Even taking just the slowest child multiply per pair (Pmax), the median Pmax/D values in table order were 1.394, 1.175, 0.064 and 0.017. This diagnostic omits IPC, conversion and staggered starts. It is neither end-to-end time nor a prediction for a native implementation. The saved parent CPU clocks are too coarse for fine occupancy estimates. No dispatch path was traced. See [FLINT's algorithm notes](https://flintlib.org/doc/algorithms/linear-algebra/integer-matrix-multiplication.html).

**Width matters more.** D executes a fixed digit schedule. G and FLINT can benefit from small operands. At side 256 mixed, D took 151.90 ms versus 8.22 ms for P. D lost every mixed trial against each control. The frozen three-use policy picks D14 for both shapes regardless of distribution. This tests the warm D14 kernel, not total three-use latency or the one-use D24 pick. Do not infer a new dispatch cutoff from two distributions. A follow-up should measure the cost of sampling widths, vary matrix and vector widths independently, and use new machines and held-out shapes.

## Arithmetic review

[Independent checks](stage14-check.py) and the original Stage 9 and 13 suites passed. The scripts use the local Windows builds. No formal verification of C, the compiler or BLAS is implied.

1. **Stage 9.** Adding the j-th non-loop label incident to a new vertex after k old vertices introduces C(k−j+2,2) triples that first touch a neighbour there, plus j new neighbour pairs. Closing with the loop adds k+1 groups with three or four copies of the new vertex. Summing these increments, the n² entry products and all 2mn corrections reproduces the implementation through 4,186. The first strict win below 1.25n² is 1,592, followed by losses starting at 1,597, 1,658 and 1,724. The permanent threshold is 1,742. The [tail bound](STAGE9-MATH.md) overlaps the scan from 2,278 onward since k²(k−63) ≥ 4k² > 196k+144 for k ≥ 67. Stage 8 first crosses at 2,014 and stays below from 2,183. The original checks passed 47 symbolic plans, 94 noncommuting comparisons and the finite graph bound. Its optimality argument is restricted to the specified simple-graph schedule. These product counts say nothing about BLAS speed.
2. **Stage 10.** For radix B the unsigned lower digits and signed top have magnitude strictly below B. A row total uses at most n digits, each incidence margin at most m+1 with loops doubled, and local forms at most eight digit magnitudes. At the allowed caps, nB ≤ 2⁶³, so the strict digit bound matters. The grouped accumulator relies on the supplied compiler's signed wrapping flag and cancellation modulo 2¹²⁸. After cancellation each convolution coefficient has magnitude below nkB² < 2¹²⁴ (k ≤ 86, radix at most 2⁵⁴ up to side 512 and 2⁵² above). A base-B carry adds at most another 2¹²⁴ by induction, safely inside signed 128 bits. Porting requires rechecking signed shifts and overflow semantics.
3. **Stages 11–13.** With balanced radix B = 2ʳ digits, depth d in {0,1,2}, t digits per block and k = 2ᵈt, a difference leaf has magnitude at most 2ᵈB/2 per digit. A convolution slot sums at most nt products including previous GEMM updates. Its absolute term sum is at most nt(2ᵈB/2)² ≤ 2⁵³. Classical binary64 products and partial sums are exact even at equality. This assumes full precision and classical accumulation with unit scales. Reduced precision or an internally transformed multiply needs its own argument. At most nine leaves with at most four placements each contribute to a coefficient, so 36·2⁵³ bounds recombination. Carry of at most that much again fits signed 64 bits since B ≥ 2¹⁶. The signed byte input domain uses w bytes, kr > 8w and the actual rounded output width fits n·2^(16w−2). The sweep verified 787,968 side/width/depth triples with 577 equality cases in the bound. These count layouts, not actual multiplications at the limit.
4. **Native probes.** Signed endpoints, aligned large differences, alternating cancellation, an odd side at 4,096 bits and both sides of the Stage 10 radix switch gave **13,956** matching scalar results across the tested paths. Stage 13's existing suite also reported 2,076 exact output checks, 1,033 invalid cases and 30 policy checks. The direct reader still relies on private stock Windows CPython 3.12 integer layout and pinned immutable rows. The mathematical bound gives no ABI guarantee. Existing DLLs were used, with no clean-room compiler or binary audit.

## Publication assessment

* [Pogue and Nicolici](https://arxiv.org/abs/2501.08889) describe Karatsuba matrix multiplication. [Van der Hoeven and Mezzarobba, §§3.4–3.5](https://www.texmacs.org/joris/amx/amx-v2.html) explicitly develop multi-limb matrix polynomials and recursive Karatsuba. Neither splitting digits nor recursive matrix Karatsuba warrants a new algorithm claim here.
* [Solomonik and Bläser](https://arxiv.org/abs/2610.26563) are relevant to aggregation. The repeated-label schedule, its correction identity and finite thresholds merit a separate comparison with existing tensor decompositions. This focused search establishes no priority or global lower bound.
* A reproducible systems note on two-column reuse, signed conversion, exactness conditions and the width-distribution failure is defensible. A broad performance paper needs additional CPUs, tuned native parallel controls, cold costs, peak memory and more independent matrices. The measured wins came from the digit paths, independently of the multiset schedule.

## Independent check of intermediate results

The [Linux probe](stage14-dot.py) compiles the original Stage 10–13 C kernels from [8d436f9](https://github.com/devamped1337/thin-panel-lab/tree/8d436f90a0fffe456b0296a0a272412314766e5a) with GCC, removing the Windows export annotation and retaining signed wrapping for Stage 10. It substitutes temporary shared objects and a serial [checked CBLAS call](stage14-dot.c) for the Windows loaders. The shim reconstructs each update from the incoming output and both digit arrays using signed 128-bit arithmetic, checks sequential partial sums, then compares every returned coefficient exactly. Python independently checks the final signed integers, including recombination and packing.

Two identical runs each matched **6,122,028 updated BLAS entries and 4,870 final integer outputs**. No address or undefined-behaviour sanitizer diagnostics appeared. These are correlated checks of the same cases. Leak detection was off. The system BLAS itself was uninstrumented. This is a correctness check on a second toolchain, with no Windows performance, concurrency or general ABI claim.

| Depth | Boundary case (side, signed bytes) | Peak absolute returned coefficient | Fraction of 2⁵³ |
|---:|---:|---:|---:|
| 0 | 1, 383 | 8,936,830,510,563,328 | 99.219% |
| 1 | 2, 367 | 8,866,459,669,233,788 | 98.437% |
| 2 | 1, 367 | 8,866,459,635,679,360 | 98.437% |

**Why the 577 equality cases have strict slack.** At depth one a difference of two balanced digits has magnitude at most B−1. At depth two the largest expression is a difference of two such differences, bounded by 2(B−1). All other leaves satisfy these respective bounds too. Both improve strictly on the layout estimates B and 2B.

At depth zero, t = k. To reach nt(B/2)² in absolute term sum, a coefficient must use every one of the t digit positions for every inner index, with every factor of magnitude B/2. The balanced interval permits only −B/2 at that magnitude. A single input with all those digits would have magnitude at least (B/2)B^(k−1) = 2^(kr−1), outside the signed w-byte domain since kr > 8w. Thus valid inputs cannot saturate 2⁵³ in these classical leaf sums. This argument does not license a larger radix without a new bound.

To repeat from the repository root, run `python3.12 -B stage14-dot.py` under stock x86-64 Linux CPython 3.12 with GCC, libasan, libubsan and LP64 libblas.so.3. The check used CPython 3.12.16, GCC 14.2.0 and Debian reference BLAS 3.12.1. In addition to the boundary cases it covers signed extremes, small and maximum byte widths, odd dimensions and direct versus grouped Stage 10 on both sides of the radix switch.

## Robustness and prior art

Treat each matrix as the independent unit. The medians of the four P/D ratios on **each** seed were 1.844 and 1.906 at 200 full, 1.230 and 1.260 at 256 full, 0.330 and 0.383 at 200 mixed, and 0.053 and 0.059 at 256 mixed. The reversal survives dropping either seed. Two matrices per cell cannot establish a population speedup. The [later Stage 15 comparison](STAGE15.md) uses an adaptive plan and different matrices. Its timings cannot replace the matched Stage 14 controls.

Przemysław Uznański's [explicit two-column example](https://github.com/izulin/thinmatmul/blob/e922bf6c181bb0025560e58036aafc817cf1a327/main.tex#L243-L277) uses paired forward and transpose products with corrections and gives a leading factor of 3/2. More importantly, his [fixed-exponent theorem](https://github.com/izulin/thinmatmul/blob/e922bf6c181bb0025560e58036aafc817cf1a327/main.tex#L147-L154) implies an asymptotic upper bound of (1+o(1))n² products over fields for two columns by padding to a panel with any fixed positive exponent below 1/2. Consequently Stage 9's 7/6 is **not** an asymptotic improvement over that theorem. Its potential interest is the explicit finite count with corrections and its ordered ring construction. Neither the theorem's hidden constants nor the two-column example settles the earliest possible finite crossing.

## Reproduce

Use the [Stage 13 environment](STAGE13.md) and build Stage 10 as well. The replay alone needs only Python and the tracked files. Sample timings are from one Windows x64 Intel family 6 model 142 system, CPython 3.12.10, sequential oneMKL, GMP 6.3.0 and FLINT 3.6.0. Clocks and affinity were uncontrolled. Use fresh paths for new measurements.

```powershell
python -B stage14-replay.py
python -B build10.py
python -B stage9-check.py
python -B stage13-test.py
python -B stage14-check.py
python -B stage14-race.py local-forward.json
python -B stage14-race.py local-reverse.json --reverse
```
