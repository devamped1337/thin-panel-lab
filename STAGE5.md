# Stage 5 · Four layouts for two columns

**Decision.** Keep the direct kernels as defaults. This exact identity reduces scalar products on moderate square matrices. It increases additions and storage, and the FP64 implementation loses both speed and numerical robustness. The large-integer results below are for CPython.

[Plan](STAGE5-PLAN.md) · [Reference](four_layouts.py) · [Coefficient tests](stage5-proof.py) · [Replay](stage5-check.py)

## From the asymptotic result to a testable identity

Przemysław Uznański's [16 December preprint](https://github.com/izulin/thinmatmul/blob/main/main.tex) motivates this experiment, especially Section 2 and the appendix paragraphs “Many layouts” and “Tiling”. The latter's sufficient parameters use a positive multiple $t$ of 16 for a nontrivial side, $s=2^{8192t}$ and $Q=s^{1/256}$. Even $t=16$ gives $s=2^{131072}$ and $Q=2^{512}$. Those are parameters of that proof. They place no lower bound on practical implementations. Here we keep just four layouts and explicitly pay for every overlap. This is a finite variant, with no claim of novelty, optimality or independent verification of the full preprint.

Let $s=abc$ and $n=2s$. Split $M$ into four $s$ by $s$ blocks, numbered in row-major order from 0. Take two three-digit indices $R,C$ with radices $(a,b,c)$. For block $h$, exchange the corresponding digits between $R,C$ at mask positions marked 1.

| Block | Mask | Local row | Local column |
|---|---|---|---|
| 0 | 000 | R₀ R₁ R₂ | C₀ C₁ C₂ |
| 1 | 011 | R₀ C₁ C₂ | C₀ R₁ R₂ |
| 2 | 101 | C₀ R₁ C₂ | R₀ C₁ R₂ |
| 3 | 110 | C₀ C₁ R₂ | R₀ R₁ C₂ |

Add the block's row and column offsets to obtain $r_h,c_h$. Every block is visited exactly once per entry since swapping the digits is its own inverse. For a common index write $X_h=M[r_h,c_h]$, $x_h=x[c_h]$, $y_h=y[c_h]$ and $d_h=x_h-y_h$. Compute

$$
z=\sum_h y_h,\qquad P_h=X_h(z+d_h),\qquad
D=\sum_h P_h-\left(\sum_h X_h\right)z=\sum_h X_h d_h .
$$

That is five products per index. For each $h$ accumulate $P_h$ and $D$ into two arrays at $r_h$. For fixed $h,r_h$ the unwanted terms, summed over its columns, are

$$
\sum_{k\ne h}\sum_{c_h} X_h y_k,\qquad
\sum_{k\ne h}\sum_{c_h} X_k d_k .
$$

Every other mask differs in precisely two places. Thus for each $k$ the column $c_k$ takes two digits from the fixed local row of $h$ and only one free digit from its column. For example, fixing block 0's row makes block 1's local column $(C_0,R_1,R_2)$. Sum $X_h$ and $X_k$ separately over the other two digits first. Multiply the two sums by $y_k$ and $d_k$ respectively, then subtract from the arrays. Across all $k$ this uses $2(a+b+c)$ products for each local row per block. Contributions from the two blocks in each block row combine to give $Mx$ and $M(x-y)$. Subtract these to recover $My$. Only distributivity and additive cancellation were used. Every matrix factor stays on the left.

## Count both products and sums

For two columns there are $5s^2+8s(a+b+c)$ bilinear products. For equal radices this is $1.25n^2+O(n^{4/3})$. The bound here applies to the specified factorization. Arbitrary dimensions can require padding or a fringe. The count is strictly below the Hopcroft–Kerr count $(3n^2+n)/2$ cited in Section 2 exactly when $s+1>8(a+b+c)$, equivalently $s\ge 8(a+b+c)$. That benchmark is an upper bound, not a lower bound. Our earlier [pair formula](METHOD.md) uses $3n(n+1)/2$ products.

The reference counts additions into zero and counts subtraction as one addition. Preparation takes $3s^2$ for the four-entry sums plus $24s^2$ for the two sets of twelve correction sums. Application uses 19 additions per common index (3 for $z$, 4 for the arguments, 4 for $D$ and 8 accumulations), one per correction product and $2n$ for vector differences and recovery. Direct accumulation takes $2n^2$ additions. Even **after** preparation, the four-layout schedule at 1024 takes 5,081,088 additions and subtractions versus 2,097,152 direct. A product saving alone is a poor prediction for a machine with fused multiply-add.

| n | Radices | Direct products | Hopcroft–Kerr | Four products | Prep adds | Apply adds |
|---:|:---|---:|---:|---:|---:|---:|
| 128 | 4 × 4 × 4 | 32,768 | 24,640 | 26,624 | 110,592 | 84,224 |
| 240 | 4 × 5 × 6 | 115,200 | 86,520 | 86,400 | 388,800 | 288,480 |
| 256 | 4 × 4 × 8 | 131,072 | 98,432 | 98,304 | 442,368 | 328,192 |
| 432 | 6 × 6 × 6 | 373,248 | 280,152 | 264,384 | 1,259,712 | 918,432 |
| 512 | 4 × 8 × 8 | 524,288 | 393,472 | 368,640 | 1,769,472 | 1,287,168 |
| 1,024 | 8 × 8 × 8 | 2,097,152 | 1,573,376 | 1,409,024 | 7,077,888 | 5,081,088 |
| 1,536 | 8 × 8 × 12 | 4,718,592 | 3,539,712 | 3,121,152 | 15,925,248 | 11,381,760 |

## Exact integers

Each entry is a median of six **baseline time divided by four-layout time** ratios. Higher than 1 favours four layouts. Parentheses count faster rounds out of six. “Apply” times the call immediately after building a plan. “Full” includes building it, applying it once and dropping it. Direct needs no plan.

| Side | Bits | vs direct apply | vs direct full | vs pair apply | vs pair full |
|---:|---:|---:|---:|---:|---:|
| 128 | 64 | 0.452 (0) | 0.093 (0) | 0.963 (2) | 0.298 (0) |
| 256 | 64 | 0.621 (0) | 0.116 (0) | 0.987 (2) | 0.295 (0) |
| 256 | 512 | 0.841 (0) | 0.350 (0) | 0.883 (1) | 0.453 (0) |
| 256 | 2048 | 1.178 (6) | 0.934 (0) | 0.973 (2) | 0.819 (0) |
| 256 | 4096 | 1.320 (6) | 1.140 (6) | 0.974 (2) | 0.898 (1) |
| 432 | 512 | 0.955 (2) | 0.393 (0) | 0.930 (0) | 0.482 (0) |
| 432 | 2048 | 1.303 (6) | 0.996 (2) | 1.051 (4) | 0.862 (1) |
| 432* | 4096 | 1.235 (5) | 1.052 (4) | 1.008 (3) | 0.893 (1) |

CPython 3.12.10, one seeded matrix per case, signed entries of exactly the indicated bit length. Each of the six permutations of method order gets a fresh vector pair. All three results were required to equal independent row-wise sums of products. Garbage collection was disabled within each timed section. The baseline is a Python loop that updates both outputs together. Comparisons do not cover GMP, compiled exact arithmetic or another system's fastest implementation. “Apply” isolates the computation but does not measure a long stream of requests to one resident plan.

The 256-row, 4096-bit case beat direct in all six rounds including setup. Pair was faster overall. At 432 rows and 2048 bits the 5.05% median throughput advantage over prepared pair came from four wins in six rounds and disappeared with setup. Even there, the separate median apply times were 2.627 s for four and 2.531 s for pair. Paired ratios and ratios of medians can disagree on noisy data. The starred 432-row follow-up at 4096 bits was added after reviewing those results. Its run overlapped a [pilot FP64 benchmark](stage5-concurrent.json) and carries extra timing noise. It is included for transparency and excluded from the main conclusions. No full comparison consistently beats pair.

## FP64 performance and cancellation

Windows x64, Core i5-8350U, .NET 11, sequential LP64 oneMKL 2026.3. Seven sides, two seeded passes in opposite size order, widths 2 and 8. The direct comparison uses four rows of 128-bit FMA at width 2 and the existing Stage 3 assembly generator and saved profile at width 8. Intel uses a prepared DGEMM JIT plan for each shape. Four layouts uses scalar doubles for two columns or four simultaneous pairs in AVX vectors for eight. The latter pairs columns 0–3 with 4–7.

**Time multiples** below use four-layout time divided by baseline time. Lower is better. Each entry takes the median of eight paired ratios per shape and seed, then the median across the 14 observations per width. The pilot overlapped the exploratory integer run. These scores come from a fresh run after that work stopped.

| Width | Apply / direct | Apply / Intel | Rebuild and apply / direct | Rebuild and apply / Intel | Apply wins vs direct |
|---:|---:|---:|---:|---:|---:|
| 2 | 6.52× | 11.90× | 88.48× | 158.59× | 0/14 |
| 8 | 10.12× | 10.10× | 113.59× | 121.69× | 0/14 |

Each pass times repeated calls on the same inputs, with calibrated repetition counts per method, rotating and reversing order. Times are stopwatch ticks per batch. JIT creation, matrix-independent plan allocation and code generation are outside the timer. Rebuild includes recomputing all matrix forms in preallocated storage. The managed implementation stores eight indices and five doubles per common index plus correction tables, so it moves much more data than the compact direct matrix. These measurements cover this implementation and machine only.

The harness compares all four outputs against row-wise fused multiply-add. Small integer inputs must match exactly. For uniform random values in [−1,1), the worst relative column 2-norm error for four layouts was 5.23 × 10⁻¹⁵. Multiplying just the first half of the input columns by 2⁴⁰ raised the worst unscaled-column error to **0.349%**. Direct agreed with the reference and Intel stayed below 1.2 × 10⁻¹⁶. Large terms from one vector cancel when recovering the other. This deliberate stress test exposes sensitivity to relative scaling, even when ordinary random inputs look fine.

## Reproduce

From the repository root, Python 3.12 with its standard library suffices for the exact checks and replay of the saved results.

```powershell
python -B stage5-proof.py
python -B stage5-check.py
```

The five test groups include exhaustive ordered-coefficient expansion at sides 2, 12, 16, 24 and 48, instrumented arithmetic counts, noncommuting 2×2 matrices modulo 101, layout bijections, threshold checks and malformed inputs. This is a direct algebraic argument with executable checks. No Lean verification is claimed.

For new measurements, run each command separately and wait for completion. Use fresh paths. The FP64 runner requires the same Windows x64 AVX2/FMA setup as [Stage 3](STAGE3.md), modern PowerShell with .NET 11, Zig and the pinned oneMKL files. Skip the fetch commands if already installed. The runner builds the assembly baseline from the checked-in profile. It does not modify the profile or select a new dispatch policy.

```powershell
python -B stage5-integers.py
python -B stage5-followup.py
python fetch-zig.py
python fetch-mkl.py
pwsh -NoProfile -File ./stage5-host.ps1
python -B stage5-check.py --int stage5-int-local.json --extra stage5-extra-local.json --fp stage5-fp-local.json
```

[Exact timing script](stage5-integers.py) · [Follow-up](stage5-followup.py) · [FP64 source](Stage5.cs) · [Host](stage5-host.ps1) · [Integer data](stage5-integers.json) · [Follow-up data](stage5-extra.json) · [Isolated FP64 data](stage5-isolated.json)
