# Row spacing and reuse in eight-column multiplication

The [follow-up experiment](TILES.md) tests 13 row spacings, removes the extra packed matrix and measures setup across 1, 8 and 32 panels.

**The four-row direct kernel won 27 of 28 comparisons against the original direct kernel.** The median within-row speedup was 1.29×. Rearranging the paired kernel helped in every comparison with its predecessor, yet even the faster packed variant lost to the faster direct variant in all 28 cases.

The experiment uses a single Intel Core i5-8350U with .NET 11, AVX2, FMA and Float64. Each case multiplies an n × n dense matrix by an n × 8 panel. The 28 rows come from seven sizes, two seeds and two passes on the same CPU. They are repeated observations, not independent machines. Timings exclude preparation unless explicitly labelled. Both algorithms already have the right panel in the required eight-wide layout.

## Moving the data

The [pair identity](METHOD.md) needs A[i,j] and A[j,i] together. Originally, one read moved along a row and the other down a column. The two new layouts put both entries side by side for each i < j.

| Kernel | Inner loop | Additional stored doubles beyond A, row and column sums |
|---|---|---:|
| Pair | Read across and down, load the saved difference | n(n−1)/2 |
| Packed2 | Stream both entries, subtract on demand | n(n−1) |
| Packed3 | Stream both entries and the saved difference | 3n(n−1)/2 |

Packed2 repeats a subtraction per pair of indices on four SIMD lanes. It beat Pair in 28 of 28 comparisons. Packed3 beat Pair in 26. This separates saving arithmetic from saving time. At 1,024 rows, Packed2 was 2.58–3.37× as fast as Pair, while still taking 1.68–2.63× the time of Direct4. Packed2 also paid a one-time setup cost of 8.97–13.43 ms at that size.

Direct4 applies the conventional formula to four output rows together. It loads each right-hand row once for four left-hand coefficients. The original direct implementation processes one output row with two partial accumulators. Direct4 changes the summation order and the number of independent accumulators as well as load reuse, so the speed difference cannot be assigned solely to fewer loads.

### Four runs at n = 1,024

Median ms per eight-column panel. Direct and Direct4 have no extra matrix packing. Setup2 is separate from Packed2.

| Run | Seed | Direct | Direct4 | Pair | Packed2 | Packed3 | Setup2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31415 | 1.630 | 1.295 | 8.748 | 3.388 | 3.252 | 13.426 |
| 1 | 57641 | 1.526 | 1.076 | 7.149 | 2.611 | 3.602 | 9.739 |
| 2 | 31415 | 1.364 | 1.300 | 7.356 | 2.182 | 2.243 | 8.973 |
| 2 | 57641 | 1.258 | 0.906 | 6.367 | 2.385 | 2.544 | 9.766 |

## Same arithmetic, different row spacing

The second pass added a separate control. Each row of the original matrix is copied to a fresh buffer with 0, 1, 8 or 24 unused doubles after it. Logical dimensions, values and operation order stay fixed. The same strided kernel processes all four buffers. Padding is filled with NaNs, and the output must be bit-identical to Pair. The copy is excluded from the timings.

| Logical n | Physical stride with 24 extra doubles | Time relative to zero padding, seed 31415 | Seed 57641 |
|---:|---:|---:|---:|
| 512 | 536 | 0.82× | 0.87× |
| 1,000 | 1,024 | 1.94× | 1.93× |
| 1,024 | 1,048 | 0.64× | 0.40× |

When n = 1,000, adding 24 doubles creates an 8,192-byte stride and almost doubles time. At n = 1,024 the same padding moves away from that stride and reduces time. This is consistent with a memory-layout penalty. These observations cannot distinguish cache-set conflicts, translation effects, prefetch behaviour or interaction with allocation addresses. Counters and tests on other CPUs would be needed. No claim about production BLAS, GPU performance or the asymptotic bound follows.

## Reproduce

In a fresh x64 PowerShell 7 process with .NET 11 on an AVX2/FMA CPU, run from the repository root. The runner refuses to overwrite an existing output. Node.js reads the results without dependencies.

```powershell
node layout-check.cjs
pwsh -NoProfile -File ./run-layout.ps1 -OutFile layout-local.json
node layout-check.cjs layout-local.json
```

[LayoutStudy.cs](LayoutStudy.cs) includes the original kernels as instance methods. It checks each kernel against an independent scalar loop on small integers represented exactly in Float64 and on two random panels per matrix. Both packed layouts must also match the original paired result bit for bit. The largest relative Euclidean error against the scalar loop was below 2.66 × 10⁻¹⁵. These tests use balanced random inputs. The [uneven-column stress test](METHOD.md) remains relevant.

[Raw samples](layout-samples.json) include both full passes. The first ran before the separate stride control was added. In each pass, 16 rounds cycle through the eight methods, balancing order in both directions. The second pass adds 12 rounds for each set of four stride variants. Repetitions are calibrated to about 3 ms per batch or longer, with a cap of 16,384 calls. Medians use milliseconds per invocation. The setup methods write to preallocated buffers. The multiplication methods reuse output storage and include its reset where required. The CPU was neither isolated nor held at a fixed clock. Small differences should be treated cautiously.
