# Arithmetic and checks

## Where the extra multiplications went

Start with the two-column example in [Section 2 of Uznański’s paper](https://github.com/izulin/thinmatmul/blob/e922bf6c181bb0025560e58036aafc817cf1a327/main.pdf#page=5). A literal implementation makes six calls on blocks of side n/2. Each uses (n/2)² + n products. The shared version combines the row corrections −av and −(a+b)v+bu into −av and −av+b(u−v), where a and b are the relevant row sums. The same simplification works on columns. This saves 2n multiplications and avoids summing the third matrix separately.

The pair version bypasses the block split. Let Rᵢ and Cᵢ denote row and column sums of M. Form Pᵢⱼ = Mᵢⱼ(xⱼ+yᵢ). For i < j form Tᵢⱼ = (Mᵢⱼ−Mⱼᵢ)(yⱼ−yᵢ), use the same value for Tⱼᵢ and set Tᵢᵢ = 0.

Summing row i of P gives (Mx)ᵢ + Rᵢyᵢ. Summing column i gives Cᵢxᵢ + (Mᵀy)ᵢ. Summing row i of T gives (My)ᵢ − (Mᵀy)ᵢ − (Rᵢ−Cᵢ)yᵢ. Thus subtracting Rᵢyᵢ recovers the first output. Adding the last two sums and reusing Rᵢyᵢ, then subtracting Cᵢ(xᵢ+yᵢ), recovers the second. This proof works in exact arithmetic and preserves the order of the factors.

Counting n² entries of P, n(n−1)/2 entries of T and 2n corrections gives 1.5n² + 1.5n products. No novelty or rank record is claimed. [Hopcroft and Kerr](https://doi.org/10.1137/0120004) already give the lower count 1.5n² + 0.5n for this shape via tensor permutation. The experiment asks when simpler arithmetic schedules can pay off.

## Counting the cost

| Two columns | Products | Additions and subtractions |
|---|---:|---:|
| Direct | 2n² | 2n² |
| Section 2 literal | 1.5n² + 6n | 8n² + 10n |
| Shared corrections | 1.5n² + 4n | 7n² + 12n |
| Pair | 1.5n² + 1.5n | 7n² + 2n |

These counts follow the scalar operations in the code, including additions to zero and repeated sums. They exclude indexing, allocation, comparisons and addressing. For two columns at n = 64, pair saves 1,952 products at a cost of 20,608 extra additions. A product must cost more than about 10.56 additions to break even in this simple cost model. With fused multiply-add instructions the model is less useful.

For eight columns, two Strassen splits yield 49 calls on n/4 by n/4 blocks with two columns. At n = 64 the composition uses 19,992 products and 108,032 additions versus 32,768 of each for direct evaluation. The multiplication threshold drops to 5.89 additions. Each split adds five matrix-block sums and thirteen panel-block sums including recombination. This calculation says nothing about allocation costs, and exact integer operations can have inputs of different bit lengths.

## Numerical stability

One deliberate cancellation test used 128×128 integer entries from −1,024 to 1,023, with the first input column scaled by 2⁴⁴. Measured against an exact integer reference, the second column had 0.489% relative Euclidean error for pair and 0.395% for the literal construction. Direct evaluation was exact here. Scaling one column by a power of two to match the other before applying pair, then undoing the scaling, recovered both columns exactly on this example and on the reversed imbalance. This diagnostic is specific to the inputs and offers no general stability guarantee. Timings omit this optional safeguard.

## A fixed matrix and a changing panel

A [Strassen–Winograd schedule](https://arxiv.org/abs/0707.2347) changes five left, five right and eight output sums per split into four left, four right and seven output sums. In a split with half-side m and half-width h, the added cost drops from 5m² + 13mh to 4m² + 11mh. There are seven recursive calls, stopping at width two. The code counts arithmetic independently of how much data the calls allocate or copy.

When the matrix stays fixed, compute the left forms and the two-column row sums, column sums and skew differences once. Per leaf, setup takes 2n² + n(n−1)/2 additions and subtractions. Applying the leaf takes 9 additions per unordered off-diagonal pair and 6 per row, or 4.5n² + 1.5n. The single sum xᵢ + yᵢ is reused. The number of products is unchanged.

For 128 × 128 times 128 × 8 the original hybrid takes 419,840 additions. Winograd alone takes 407,168. With a cached plan the first call takes 169,712 + 235,888 = 405,600 additions and every further call takes 235,888. These values count each addition to a zero accumulator. The 43.8% reduction per subsequent call compares to the original hybrid. Direct still takes only 131,072 additions, and can use fused multiply-add instructions.

Caching needs memory. At n = 128, 49 leaves each keep a 32 × 32 matrix, 496 differences and 64 sums. That is 77,616 stored scalar slots versus 16,384 original entries, before JavaScript runtime overhead or any other references retained by closures. Rebuild the plan if the matrix changes. The AVX2 benchmark uses four simultaneous pairs without recursion, so its storage and counts differ from those for the recursive plan.

## Limits

This is a finite-size study of a two-column identity and its compositions. It does not implement the growing-width construction in the full paper, change its hidden constants, prove a new upper bound, or establish a general GPU speedup. No Lean proof is claimed for these programs. The exact checks cover the tested shapes, and the derivation above explains the identity. The code is intended for research on synthetic dense matrices.
