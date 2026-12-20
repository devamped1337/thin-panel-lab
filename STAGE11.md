# Stage 11 · Exact integer panels through digit slicing

[Native kernels](exact11.c) · [Wrapper](exact11.py) · [Tests](stage11-test.py) · [Main trials](stage11-results.json) · [Follow-up trials](stage11-repeat.json)

**Result.** For 1,024-bit integers at side 256, a prepared split plan took 27.39 and 28.76 ms on two seeds. The direct OpenSSL BIGNUM loop took 109.23 and 73.18 ms. Setup and release reduced the speedups to 1.83× and 1.42×. At 4,096 bits and the same side, prepared speedups were 2.32× and 2.66×.

**What changed.** Stage 9's original grouping still has no reliable win at 1,024 bits. At side 256 the Stage 10 native direct/grouped time ratios were 1.026 and 0.926. Stage 11 takes a different approach. It turns a two-column problem into wider matrix products over balanced integer digits using sequential oneMKL. One Karatsuba split reduces digit convolutions. The arithmetic count from Stage 9 is unchanged. The split itself loses to plain digit slicing on some inputs.

**Tradeoff.** The split plan holds $12kn^2$ bytes of matrix digits. At side 256 and 4,096 bits, $k=218$ costs 163.5 MiB versus 32.06 MiB for the signed byte representation. Additional buffers and Python objects add to peak memory. Allocation and conversion can outweigh the savings on a single application. This is an opt-in experiment. No production or floating-point defaults changed.

## Fresh matrix and vector follow-up

Both plans stay resident. For each side and width we draw one new matrix, then four fresh vector pairs, alternating first place in ABBA order. Each result is checked against unbounded Python row dot products. A win requires strictly less time for split than OpenSSL. Ratios are paired OpenSSL time divided by split time, including vector conversion and returning Python integers. All 12 comparisons are included.

| Side | Bits | Split wins | Median speedup | Range |
|---:|---:|---:|---:|---:|
| 200 | 1,024 | 3/4 | 3.212× | 0.911–4.541× |
| 320 | 1,024 | 4/4 | 3.416× | 2.938–3.727× |
| 200 | 4,096 | 4/4 | 2.204× | 1.894–2.385× |

## Main timings

Windows x64, Intel family 6 model 142, CPython 3.12.10, OpenSSL 3.0.16 bundled with Python, sequential LP64 oneMKL 2026.3.0 with maximum thread count checked as one. The OpenSSL control calls BN_mul and BN_add from a compiled C loop, retaining matrix BIGNUMs and reusing a context, temporary and accumulators within each application. There is no Python call per scalar operation. This is a particular direct implementation. GMP, FLINT and specialised integer matrix libraries were not tested.

The [main harness](stage11-bench.py) warms each method and rotates the order across shapes, then reverses method and case order with new seeds. Each method gets one build, three fresh signed full-width vector pairs, and one release. The first pair has an independent Python oracle. All methods must agree on every pair. The table shows **prepared / one-use speedups**. The prepared value divides baseline median apply time by split median apply time. The second divides build plus first apply plus release for the baseline by the corresponding split total. Release follows the third application. Values above one favour split.

| Side | Bits | Seed | Split ms | vs OpenSSL | vs native direct | vs Stage 10 grouped | vs slices |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 | 1024 | 111280 | 5.8 | 3.487/0.755 | 4.204/0.788 | 5.835/0.701 | 1.125/0.462 |
| 256 | 1024 | 111536 | 27.39 | 3.988/1.833 | 4.741/1.287 | 4.623/1.463 | 1.276/1.225 |
| 256 | 2048 | 112560 | 146.12 | 2.116/1.404 | 3.566/1.821 | 3.451/1.411 | 0.864/0.812 |
| 256 | 4096 | 114608 | 333.08 | 2.317/2.369 | 5.509/3.175 | 3.463/2.189 | 1.793/1.401 |
| 256 | 4096 | 114609 | 313.08 | 2.656/2.089 | 4.510/2.877 | 3.913/2.381 | 1.449/1.266 |
| 256 | 2048 | 112561 | 94.22 | 2.441/1.552 | 3.612/1.785 | 3.280/1.699 | 1.098/0.876 |
| 256 | 1024 | 111537 | 28.76 | 2.544/1.423 | 3.366/1.436 | 3.636/1.503 | 0.786/0.977 |
| 128 | 1024 | 111281 | 8.64 | 1.962/1.300 | 3.150/1.162 | 3.000/1.659 | 0.921/1.005 |

These local timings show variation, particularly at small sizes. The runs have no core pinning, fixed frequency or confidence intervals. They establish neither a universal crossover nor a performance record. The comparison with OpenSSL includes changes to the arithmetic backend, data layout and algorithm. Only the slices comparison isolates the split strategy, including its choice of digit width.

## How exact multiplication fits a floating-point kernel

Represent each integer in balanced base $B=2^r$. A requested magnitude of $b$ bits uses $w=\lceil(b+1)/8\rceil$ signed bytes. The wrapper accepts any integer fitting that storage. Choose $k$ with $kr>8w$. The extra bit allows the carry when converting to digits in $[-B/2,B/2-1]$. Sign extension handles negative inputs. The maximum representable positive value is $(B/2-1)(B^k-1)/(B-1)$, enough for the signed input. The negative range is at least as large.

Write the matrix and the two-column panel as polynomials $A(z)$ and $X(z)$ with these digit matrices as coefficients. A digit of the left operand is an $n$ by $n$ matrix. For the right operand, concatenate digit pairs into an $n$ by $2k$ panel. One DGEMM per left digit adds all its products into successive positions in a wide output. Each shift by two columns advances one power of $z$. This is the **slices** control.

The **split** path rounds $k$ up to an even number and puts $t=k/2$. Split both polynomials after digit $t$. Form three convolutions with the same routine,

$$
L=A_0X_0,\qquad H=A_1X_1,\qquad D=(A_0-A_1)(X_0-X_1).
$$

Then $AX=L+z^t(L+H-D)+z^{2t}H$. This is one level of Karatsuba multiplication. It acts on digit positions. The Stage 9 construction instead groups matrix entries. For equal even digit lengths this changes four half-size convolutions to three. Each method gets its own safe digit width so the actual operation ratio varies.

### Precision bound

For unsplit digits set $t=k$ and $M=B/2$. For split digits the differences have magnitude less than $B$, so set $M=B$. The wrapper searches $r=25$ down to 16 and requires

$$
ntM^2\le 2^{53}.
$$

For each coefficient of one convolution there are at most $nt$ products, including all additions from earlier DGEMM calls. The sum of absolute values bounds every partial sum in any conventional dot-product order. Each product, partial sum and final coefficient is therefore an integer exactly representable in binary64. Ordinary multiply-add and FMA both suffice. The claim assumes classical binary64 dot products with unit scaling as on the tested path. Reduced precision and algorithms introducing other intermediate linear combinations would need separate checks.

Recombination converts each coefficient to signed 64-bit first. At most four terms of size $2^{53}$ enter a coefficient before carrying. The carry shrinks by at least $2^{16}$ per step. The signed range has ample room. The kernel uses arithmetic right shifts on Windows x64. The wrapper reserves $\lfloor(2k+1)r/8\rfloor$ bytes per result, enough for a sum of at most 512 products of signed $w$-byte integers. The output is converted to Python integers.

The native interface is private to the supplied Python wrapper. Its domain is $1\le n\le512$ and $1\le b\le4096$. It depends on the supplied build, little-endian Windows x64 and the sequential LP64 library. The test checks both layouts for every side and supported byte width, compares signed boundary values, random entries, repeated application and intentionally aligned near-extreme digits against Python integers. The argument and finite checks are not a formal verification of the linked binary.

## Reproduce

Use a fresh Windows x64 process with CPython 3.12 and its bundled libcrypto-3.dll. The same Zig and oneMKL files as earlier stages are required. Run `python -B fetch-zig.py` and `python -B fetch-mkl.py` only for missing dependencies. The wrapper configures sequential LP64 oneMKL in the calling process. Keep the native DLLs in the build directories.

```powershell
python -B build10.py
python -B build11.py
python -B stage11-test.py
python -B stage11-bench.py stage11-results.json --report
python -B stage11-repeat.py stage11-repeat.json --report
```

The tests passed 525,312 layout checks, 640 exact comparisons and nine invalid input checks. To make new measurements, run the two benchmark scripts separately without arguments using fresh output paths. The [follow-up script](stage11-repeat.py) uses different seeds. The report modes need only Python.

```python
from exact11 import prepare
plan = prepare([[2, -1], [3, 4]], bits=1024, method="split")
assert plan([5, 6], [-2, 1]) == ([4, 39], [-5, -2])
```
