# Stage 7 · Combining correction products

[Derivation and restricted optimality proof](STAGE7-BOUND.md) · [Exact reference](aligned_four.py) · [Tests](stage7-proof.py) · [FP64 implementation](Four7.cs) · [Replay](stage7-check.py)

## Result

Changing the row and column order separately inside the four blocks makes two correction families land on the same vector entries and output rows. Add their coefficients during preparation and multiply once. At side 1024 this removes 33,280 of 98,304 correction products, or 33.85%. Including the unchanged main products, the total falls 2.36% relative to Stage 6. The largest practical cost is extra setup work and less regular access to memory.

For side n = 2s with s = m²c the schedule takes **5s² + 8[s(m+c) − mc]** products for two columns. The second term is minimal for merging identical correction addresses under block-local row and column permutations with the four masks fixed. This is a restricted combinatorial result. The proof makes no global rank, priority or speed claim.

| Side | m | c | Stage 6 | Merge existing duplicates | Stage 7 | Direct |
|---:|---:|---:|---:|---:|---:|---:|
| 128 | 4 | 4 | 26,624 | 25,600 | 24,448 | 32,768 |
| 200 | 5 | 4 | 61,200 | 59,600 | 57,040 | 80,000 |
| 256 | 4 | 8 | 98,304 | 96,256 | 93,952 | 131,072 |
| 432 | 6 | 6 | 264,384 | 260,928 | 253,728 | 373,248 |
| 512 | 8 | 4 | 368,640 | 364,544 | 352,000 | 524,288 |
| 1,024 | 8 | 8 | 1,409,024 | 1,400,832 | 1,375,744 | 2,097,152 |
| 1,536 | 8 | 12 | 3,121,152 | 3,108,864 | 3,071,232 | 4,718,592 |

The middle baseline collects equal addresses with Stage 6's original coordinates. Three lines in each quadrant meet at one point, so this saves 16s products. At side 1024, changing the layout saves another 25,088. This is a count comparison only. At side 128 the new 24,448 products fall below the classical Hopcroft–Kerr count of 24,640 discussed in [Stage 5](STAGE5.md). That count is an upper bound.

At side 1024 the exact schedule uses 5,177,856 additions in preparation and 4,326,912 per application, vs 5,144,576 and 4,360,192 previously. A single use has the same total additions. These counts include accumulations into zero and are for the exact reference. SIMD reductions can differ. The code requires equal first two radices. The grid replaces the old side 240 with 200 and uses (8,8,4) at 512. All timing comparisons use matching shapes and factorizations within this stage.

## FP64 results

[Raw data](stage7-fp.json) · [Harness](Stage7.cs) · [Runner](stage7-host.ps1)

Windows x64, i5-8350U, .NET 11, sequential oneMKL 2026.3. The comparison uses the final Stage 6 strip kernels, a four-row direct FMA loop at width 2, the saved Stage 3 assembly profile at width 8, and a prepared Intel JIT. Both four-layout plans use preallocated storage. Rebuild includes forming the matrix-dependent tables on every call. Allocation, geometry and JIT setup are outside the timer.

Ratios are baseline time divided by Stage 7 time. Higher than 1 favours Stage 7. Six balanced rotations per size and seed give a median paired ratio. Each summary takes the median over seven sides and two seeds. The second pass reverses size order. At width 8 each call evaluates four pairs together.

| Columns | Prepared vs Stage 6 | Wins | Rebuild + apply vs Stage 6 | Wins | Prepared vs direct | Prepared vs Intel |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1.028× | 9/14 | 0.799× | 0/14 | 0.300× | 0.205× |
| 8 | 0.968× | 6/14 | 0.815× | 0/14 | 0.167× | 0.197× |

The prepared results are mixed. The old method lets both block rows share vector loads. After alignment those lookups can differ, and building the compact tables involves additional indexing. No hardware counters were collected to apportion the loss. Direct and Intel won every comparison with the new prepared path. The fast defaults stay unchanged.

Random inputs and a second right-hand side on the same plan had worst relative column 2-norm error below 3.02 × 10⁻¹⁵ against row-wise fused multiply-add. Scaling the first half of the right-hand side by 2⁴⁰ gave worst relative error of 0.171% for the smaller columns, compared with 0.174% in Stage 6. Avoid the experimental method when column magnitudes differ substantially.

## Exact integer timings

[CPython code](stage7-integers.py) · [Initial run](stage7-int.json) · [Follow-up](stage7-repeat.json)

CPython 3.12.10 on the same machine. Each case uses one matrix of signed integers of the specified bit length and four vector pairs. Four balanced orderings compare direct, the older pair formula, Stage 6 and Stage 7. Full timings include preparation, one application and dropping the plan. All 112 outputs across both runs were required to agree with independent row sums of products. The comparisons apply to Python implementations, without a compiled multiprecision baseline.

| Side | Bits | Run | Apply vs Stage 6 | Full vs Stage 6 | Full vs pair | Full vs direct |
|---:|---:|:---|---:|---:|---:|---:|
| 128 | 64 | Initial | 0.832× | 1.088× | 0.468× | 0.262× |
| 256 | 512 | Initial | 0.951× | 0.988× | 0.785× | 0.592× |
| 256 | 2048 | Initial | 0.961× | 0.919× | 0.889× | 1.012× |
| 256 | 4096 | Initial | 1.025× | 1.010× | 1.096× | 1.250× |
| 256 | 4096 | Follow-up | 1.070× | 1.064× | 1.012× | 1.391× |
| 432 | 2048 | Initial | 1.019× | 1.030× | 1.036× | 1.254× |
| 432 | 2048 | Follow-up | 1.006× | 1.006× | 0.950× | 1.200× |

The two cases with the best initial full ratios against pair were selected for a second seed with changed order. At 256 rows and 4096 bits, across eight paired full timing ratios the median was 1.292× direct (8 wins), 1.027× pair (7 wins) and 1.039× Stage 6 (5 wins). At 432 rows and 2048 bits the same comparisons gave 1.200× (6 wins), 1.022× (5 wins) and 1.030× (5 wins). Treat these as exploratory. Small samples, selection after the first run and considerable round-to-round variation limit the evidence for a speed advantage.

## Reproduce

Python 3.12 with the standard library suffices for the arithmetic checks and replay. The standalone FP64 smoke test runs 416 exact comparisons across 52 factorizations, both widths, new inputs and plan rebuilds. It requires PowerShell 7.7 with .NET 11. The [six Python tests](stage7-proof.py) cover ordered coefficients, operation counts, merged buckets, the local lower bound, noncommutative inputs, coincident rows and malformed inputs.

```powershell
python -B stage7-proof.py
python -B stage7-check.py
pwsh -NoProfile -File ./stage7-smoke.ps1
```

For new timings use the [Stage 3 setup](STAGE3.md) on Windows x64 with AVX2, FMA, the pinned Zig assembler and oneMKL. Run each measurement separately from the project root. Existing output paths are protected. The FP64 plan is mutable and intended for a single caller.

```powershell
python -B stage7-integers.py
python -B stage7-integers.py --repeat
pwsh -NoProfile -File ./stage7-host.ps1
python -B stage7-check.py --int stage7-int-local.json --repeat stage7-repeat-local.json --fp stage7-fp-local.json
```
