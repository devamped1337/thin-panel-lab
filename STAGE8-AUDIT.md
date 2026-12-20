# Stage 8 · Prior art and independent checks

19 December 2026 · Review of [the Stage 8 snapshot](https://github.com/devamped1337/thin-panel-lab/tree/da5241b7ed1d2629edf9007b2fed0f11935d37a3) · [Derivation](STAGE8-MATH.md) · [Measurements](STAGE8.md) · [New checker](stage8-audit.py)

**Assessment.** The subset grouping has an exact published antecedent. The use of sums to cancel unwanted products has substantial prior art. I did not locate an earlier source spelling out the entire two-column schedule, including these two mixed corrections and the incomplete-edge count. This search cannot establish priority. The most defensible description is an explicit two-column implementation using a classical subset partition, with finite operation counts and reproducible tests.

## What is already known?

| Source | Correspondence to Stage 8 | Limit of the comparison |
|---|---|---|
| J. J. Quinn and A. T. Benjamin, [Strong Chromatic Index of Subset Graphs](https://math.hmc.edu/benjamin/wp-content/uploads/sites/5/2019/06/Strong-Chromatic-Index-of-Subset-Graphs.pdf), Journal of Graph Theory 24 (1997), 267–273, Lemma 3 | They partition edges by symmetric difference and intersection. With equal subset sizes $t$ and empty intersection, the color is precisely the union $T$. The two sides of the graph distinguish $(A,B)$ from $(B,A)$. | This is the exact complete-layer partition. Their object is a graph coloring. |
| C. Shangguan, Y. Zhang and G. Ge, [Centralized coded caching schemes: A hypergraph theoretical approach](https://arxiv.org/abs/1608.03989), Section IV, Scheme 1 and Theorem IV.2 | Set $a=b=t$. For each union there are $\binom{2t}{t}$ ordered pairs, including six when $t=2$. | The counting factor has a published precedent in coded caching. |
| E. Solomonik and M. Bläser, [Simultaneous Matrix Multiplication by Tensor Contraction Aggregation](https://arxiv.org/html/2610.26563v2), Section 3, equations 11–14 and Definition 4 | Aggregate products over symmetric index sets and sum over a coordinate before multiplying to correct lower-order terms. | Closely related technique. Their symmetric contraction formulas do not by themselves specify which corrections to apply here to an arbitrary nonsymmetric matrix. |
| P. Uznański, [Thin Matrix Multiplication in O(N²) Time](https://github.com/izulin/thinmatmul/blob/main/main.tex), Theorem 1.1, Section 2 and the appendix on multiple layouts | Shares products between layouts and aggregates cross terms. Its product guarantee for a fixed positive width exponent below one half also bounds two columns, by zero padding. | The reported $n^2+O(n^{2-\lambda})$ already gives asymptotic coefficient one. Stage 8 does not improve that asymptotic result. |

Other search terms included induced matchings, Kneser and subset graphs, disjointness, strong edge coloring, trilinear aggregation, symmetric tensor contractions, rectangular rank, and Hopcroft–Kerr. I also checked [Lee's thin rectangular multiplication paper](https://arxiv.org/html/2612.07975v1) and the [Hopcroft–Kerr construction in the matrix multiplication catalog](https://github.com/solven-eu/matmulcatalog/blob/master/research/hopcroft-kerr-2np/CONSTRUCTIVE_METHOD.md). This was a targeted search of accessible public sources and indexed literature. Unindexed work and algebraically equivalent presentations under other names remain possible.

## Why the leading coefficient appears

Let $q=\binom{2t}{t}$. For each complete union group the old partition supplies $q$ directed entries. Our calculation uses those $q$ primary products plus one product for the entire sum. Since the fraction of overlapping pairs vanishes for fixed $t$, the leading factor is $(q+1)/q$. This explains the factor without treating the binomial coefficient as a new discovery.

A separate check of the cancellation is to turn on just one off-diagonal matrix entry $M_{AB}$. Its primary product puts $M_{AB}x_B$ into the first output at $A$ along with $M_{AB}y_U$ for each active $U\ne B$. The shared difference puts $M_{AB}d_B$ at every active output, where $d=x-y$. The row and column sums in the initialization remove the errors at $A$ in the first channel and $B$ in the second. When the group has just two entries this finishes the calculation. Otherwise every remaining mixed label has a unique nonempty proper external part $U\setminus A$ in the first channel or $U\setminus B$ in the second. The corresponding marginal removes that term exactly once. Keeping the matrix factor on the left preserves multiplication order. The same argument works on a partial group provided every present endpoint receives the difference even if its complement is absent.

## Finite counts and the 5/4 threshold

A threshold for the number of scalar products says nothing by itself about wall time. It also compares with $5n^2/4$ alone, not the full Stage 7 expression. For the exact edge ordering and implementation in this snapshot, $P<5n^2/4$ holds precisely for integer sides in

$$
[2014,2017]\ \cup\ [2071,2086]\ \cup\ [2128,2159]\ \cup\ [2183,\infty).
$$

Here is a finite check and a tail proof. Let $m$ be minimal with $n\le\binom m2$, write $r=\binom m2-n$, and let $b=m-1-r$. Put $e=m-2$ when $b=1$, $e=1$ when $b=2$, and $e=0$ otherwise. Expanding the [edge count](STAGE8-MATH.md) for $n\ge6$ gives

$$
4P-5n^2=
\frac{m(m-1)(-m^2+65m-84)}{12}
+(m^2-17m+24)r-4\binom{r+1}{3}-r^2-8e.
$$

For $m\ge78$ the first term is less than $-m^3$, since
$(m-1)(m^2-65m+84)-12m^2=m^2(m-78)+149m-84>0$.
The next term is less than $m^3$ since $0\le r\le m-2$, and all other terms are nonpositive. The checker compares two counts for every side 1 through 4096, verifies the expansion for sides 6 through 4096, and checks every transition. This overlaps the tail proof, which starts at side 2927.

For the **complete layers only**, scanning the exact formula gives the first side below the same threshold.

| Label size | Main coefficient | First symbol count | First complete side |
|---:|---:|---:|---:|
| 2 | 7/6 | 64 | 2,016 |
| 3 | 21/20 | 49 | 18,424 |
| 4 | 71/70 | 62 | 557,845 |
| 5 | 253/252 | 81 | 25,621,596 |

These are arithmetic evaluations, not benchmarks or feasibility claims. For example the complete five-symbol test at side 252 took 110,629 products, about $1.742n^2$. The fixed-$t$ estimate does not permit taking $t$ arbitrarily large at a fixed side.

## Verification

Run the following from the repository root. The new Python checker imports the two implementations directly and uses its own arithmetic types. It checks the matrix/vector order of each product and expands the integer coefficients of every output separately. Its second count computes group and margin totals from the vertex degrees. It does not use the prior symbolic test classes.

```powershell
python -B stage8-audit.py
python -B stage8-proof.py
python -B stage8-check.py
pwsh -NoProfile -File ./stage8-smoke.ps1
```

The independent expansions passed for 27 edge shapes and six complete layers (4,1), (6,2), (7,3), (8,4), (9,4) and (10,5), written as (symbols, label size). The seven original test groups and 984 FP64 exact comparisons passed again. Replaying the saved timing data confirmed the 32 prepared FP64 losses against Stage 7. No new timing trial was used here. The general proof is a mathematical argument with finite checks. It has not been verified by a proof assistant or an independent referee.
