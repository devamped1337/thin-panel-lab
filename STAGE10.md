# Stage 10 · Native exact two-column multiplication

[Native code](exact10.c) · [Python wrapper](exact10.py) · [Correctness tests](stage10-test.py) · [Main measurements](stage10-results.json) · [Reuse measurements](stage10-repeat.json)

**Result.** Stage 9's grouping translates into a repeatable time saving for the 4,096-bit integer inputs tested here. At side 256, it cut prepared time by 23.8–24.6% and one-use time by 18.2–18.4% against a direct kernel using the same native arithmetic.

**Choice of method.** Prefer native direct for the tested short integers. At 2,048 bits the prepared ratios range from approximately tied to 1.11×, with little or no one-use gain. Try grouping at 4,096 bits. These measurements cover one CPU and a small grid. No universal crossover, performance record or improvement to the arithmetic count is claimed.

## Reuse check on two more sides

After the first 4,096-bit result, we chose two additional sizes and fresh seeds. Both native plans remain in memory for one matrix per size. Four fresh vector pairs run in alternating first-position order (direct, grouped, grouped, direct). Every result is compared with unbounded Python dot products. The metric is the median of four paired direct/grouped time ratios, including vector packing and result conversion. Setup is excluded.

| Side | Bits | Grouping wins | Median speedup | Range |
|---:|---:|---:|---:|---:|
| 200 | 4,096 | 4/4 | 1.187× | 1.118–1.265× |
| 320 | 4,096 | 4/4 | 1.330× | 1.306–1.385× |

## Main timings

Single-threaded Windows x64, Intel family 6 model 142. Each seed recreates the Stage 9 matrix and its first two signed full-width vectors. Cases run in opposite orders for the second seed. The two Python controls run once each, before the native methods on seed one and after them on seed two. The three native methods run three times each in cyclic order, reversed on the second seed. Each call constructs one plan, applies it, then releases it. All five implementations must agree. The direct Python loop operates on unbounded integers.

**Speedup = baseline time / grouped native time.** Each cell gives prepared / one-use speedups from the ratio of median times for each method within that seed. One use includes setup, application and release. Values above 1 favour native grouping. The direct native comparison isolates grouping with matched digit width, multiplication loop, conversion and compiler. The 48-bit comparison changes digit width while retaining the grouping. Differences from Python include the language and the representation change.

| Side | Bits | Seed | Grouped apply (ms) | vs Python Stage 9 | vs native direct | vs grouped 48-bit | vs Python direct |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 64 | 91520 | 2.936 | 10.190/7.368 | 0.303/0.834 | 0.999/1.058 | 3.691/1.048 |
| 256 | 2048 | 93760 | 449.729 | 2.652/2.346 | 1.003/0.909 | 1.260/1.182 | 3.295/2.384 |
| 256 | 4096 | 95808 | 1553.236 | 2.067/1.974 | 1.327/1.226 | 1.332/1.324 | 2.491/2.084 |
| 432 | 2048 | 94112 | 1192.014 | 2.357/2.057 | 1.112/1.001 | 1.155/1.127 | 3.415/2.468 |
| 1592 | 16 | 94400 | 124.098 | 17.475/5.785 | 0.167/0.975 | 1.117/1.031 | 6.258/0.801 |
| 1592 | 16 | 94401 | 121.68 | 21.759/4.803 | 0.252/0.645 | 1.224/0.870 | 9.713/0.874 |
| 432 | 2048 | 94113 | 1074.62 | 2.115/1.848 | 1.000/0.911 | 1.141/1.111 | 2.609/1.924 |
| 256 | 4096 | 95809 | 1097.359 | 2.351/2.159 | 1.313/1.222 | 1.297/1.231 | 2.837/2.365 |
| 256 | 2048 | 93761 | 324.954 | 2.412/2.193 | 1.077/0.983 | 1.174/1.089 | 2.939/2.183 |
| 128 | 64 | 91521 | 1.456 | 8.459/9.720 | 0.364/0.670 | 1.001/0.905 | 3.454/0.779 |

Absolute times vary substantially between passes. The two seeds are checks of direction, not confidence intervals. The large ratios versus Python on short integers coexist with substantial losses against the native direct loop. Neither native method was compared with an optimized external big-integer library. No core pinning or frequency control was used.

The final test run passed 820 exact output comparisons, checked the vertex count at all 2,048 supported sides and exercised seven invalid inputs. Tests include incomplete layers, both digit strategies, extreme signed inputs and repeated application. See [main harness](stage10-bench.py) and [reuse harness](stage10-repeat.py).

## How to run

Use 64-bit CPython on Windows x64. The experiment used Python 3.12.10 and the repository's Zig 0.14.1 compiler subset. Run `python -B fetch-zig.py` only if that dependency is absent. From the project directory run

```powershell
python -B build10.py
python -B stage10-test.py
python -B stage10-bench.py stage10-results.json --report
python -B stage10-repeat.py stage10-repeat.json --report
```

For new measurements run `python -B stage10-bench.py` and then `python -B stage10-repeat.py` separately with unused output filenames. Both save full records and print compact summaries. The report modes only need the Python sources and JSON files.

```python
from exact10 import prepare

M = [[2, -1], [3, 4]]
plan = prepare(M, bits=64, grouped=False)
assert plan([5, 6], [-2, 1]) == ([4, 39], [-5, -2])
```

Use `grouped=True` to try the Stage 9 schedule. Reuse the same plan for new columns of the same matrix. The Python wrapper includes conversion of both input vectors and the results in the measured apply time. Conversion of the matrix, allocation and margin building are charged to setup. The grouped kernel generates the four-multisets and computes each group total during application. It retains the Stage 9 product count. Only the exact integer experiment uses this DLL. Existing paths are unchanged.

## Why the output is exact

Let $n$ be the side, $r$ the radix exponent and $k$ the digit count. The wrapper accepts sides 1 through 2048 and a requested magnitude of 1 through 4127 bits, excluding sign. The default uses $r=54$ for $n\le512$ and $r=52$ above that. The control uses $r=48$. For a requested magnitude $b$ we choose $k=\lceil8\lceil(b+1)/8\rceil/r\rceil\le86$. Inputs must fit signed little-endian storage of $\lfloor kr/8\rfloor$ bytes. This may allow some extra bits. Python rejects overflow before native code runs.

The unpacker sign-extends each integer into $k$ digits in base $B=2^r$. Only its top digit is signed. Treat the digit array as a polynomial evaluated at $B$. Convolve these arrays exactly as formal polynomials, postponing all carries until both outputs have been accumulated.

1. **Operand bounds.** Each input digit has magnitude below $B$. The longest matrix sum is a row or column with at most $n$ terms. A non-anchor margin contains at most 66 terms including a repeated loop. Group totals have at most six. The vector factors are bounded by $8B$ since the six-position sum adds at most one difference. For $r=54$ we have $nB\le2^{63}$ and for $r=52$ we have the same bound. The 48-bit control has additional headroom. The strict digit bounds keep every signed 64-bit operand in range.
2. **Intermediate arithmetic.** The supplied build enables `-fwrapv`. Each digit multiplication widens before multiplying. Additions and subtractions of the signed 128-bit convolution coefficients implement arithmetic modulo $2^{128}$. This is intentional. The [Stage 9 identity](STAGE9-MATH.md) works over this polynomial ring, so the cancellation holds coefficient by coefficient even if a temporary wraps. Ordered entries are counted once by retaining one instance of each row label in a group. Its complementary label is determined uniquely. All six positions, including repeats, participate in the sum and broadcast when their labels exist.
3. **Recovering the integer.** Each final coefficient is the sum of at most $nk$ digit products. Its magnitude is below $nkB^2$, which is below $2^{124}$ in every supported layout. Thus the signed representative of every final coefficient is the exact integer coefficient. The final arithmetic right shift by $r$ propagates carry, including negative carry. The carry is bounded by $2^{124}/(B-1)+2$, leaving ample signed headroom. The output uses $\lfloor(2k+1)r/8\rfloor$ bytes. A dot product has magnitude below $nB^{2k}$, so even after byte rounding the spare digit covers the sign and the factor $n$.
4. **Scope.** The DLL is private to the checked Python wrapper, which provides dimensions, aligned scratch storage and input lengths. It assumes the project's Windows x64 compiler and arithmetic right shift. The matrix plan is a snapshot. There is no automatic CPU dispatch, assembly tuning, threading, or change to floating-point behaviour. Large plans can consume several GiB near the limits. Matrix storage alone takes $8k(n^2+2mn)$ bytes for $m$ vertices, with $m=0$ for direct. Python inputs and packed buffers need additional memory.
