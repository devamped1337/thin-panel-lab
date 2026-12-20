# Stage 8 · Six-entry groups and larger subsets

**[Prior art and independent checks](STAGE8-AUDIT.md)** · [Audit code](stage8-audit.py)

The grouping by equal unions appears in earlier graph coloring and coded caching work. This report evaluates a particular two-column arithmetic schedule. Priority for the full schedule is unresolved.

[Construction and count](STAGE8-MATH.md) · [Exact edge code](edge_groups.py) · [General subset code](subset_groups.py) · [FP64 code](Edge8.cs) · [Tests](stage8-proof.py) · [Replay](stage8-check.py)

**Decision.** Keep the existing defaults. This algorithm reduces the leading two-column product coefficient from 5/4 for the four-layout family to 7/6 using edges, and supports arbitrary matrix sides. In measurements it lost to prepared Stage 7 on every FP64 comparison. In two large Python integer cases it beat direct consistently but did not beat Stage 7 consistently.

## What changed

Instead of swapping digits within four blocks, label matrix rows and columns by edges. On each set of four vertices, the six ordered pairs of opposite edges use seven main products. The two output channels share these products. Collect unwanted terms by external vertex before multiplying. One correction sums two vector inputs with a common coefficient and another sends one product to two outputs. Intersecting edges use the older two-entry grouping. This changes the grouping itself, leaving the restricted [Stage 7 bound](STAGE7-BOUND.md) intact.

The reference also works on complete layers of t-element subsets. For fixed t the leading product coefficient is 1 + 1/binomial(2t,t). At t = 3 this gives 21/20 but lower-order terms can dominate. Only the t = 2 implementation was timed. The argument and executable checks make no novelty or global optimality claim.

| Side | Direct | Stage 7 | Stage 8 | Stage 8 / side² |
|---:|---:|---:|---:|---:|
| 128 | 32,768 | 24,448 | 24,576 | 1.5000 |
| 200 | 80,000 | 57,040 | 57,430 | 1.4358 |
| 256 | 131,072 | 93,952 | 91,800 | 1.4008 |
| 432 | 373,248 | 253,728 | 251,093 | 1.3454 |
| 512 | 524,288 | 352,000 | 350,528 | 1.3372 |
| 1024 | 2,097,152 | 1,375,744 | 1,348,273 | 1.2858 |
| 1536 | 4,718,592 | 3,071,232 | 2,978,264 | 1.2624 |
| 2016 | 8,128,512 | 5,232,864 | 5,078,640 | 1.2496 |

The final side is the complete graph on 64 vertices. Even including corrections the two-column product count falls 1,680 below 5n²/4. It is 154,224 below the tested Stage 7 schedule with radices (12,12,7). These figures count bilinear products only. At sides 128 and 200, Stage 7 uses fewer products.

## Timing results

All ratios use paired baseline time divided by Stage 8 time. Above one favours Stage 8. Intel i5-8350U on Windows x64. These are single-machine observations. Each stage was remeasured on identical inputs within the same process.

### FP64

[Raw timings](stage8-fp.json) · [Harness](Stage8.cs) · [Runner](stage8-host.ps1)

| Width | Prepared vs Stage 7 | Wins | Rebuild and apply vs Stage 7 | Wins | Prepared vs direct | Prepared vs Intel |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.483× | 0/16 | 0.789× | 3/16 | 0.160× | 0.101× |
| 8 | 0.524× | 0/16 | 0.808× | 3/16 | 0.100× | 0.104× |

Six balanced timing orders per seed and side. Each score is the median of the six paired ratios. The table reports the median of 16 scores per width across eight sides and two seeds in opposite size orders. Rebuild covers matrix-dependent work in preallocated plans. Graph construction, allocation and JIT compilation are outside timing. Direct uses the Stage 5 two-column FMA loop or the saved Stage 3 assembly profile for eight columns. Intel uses sequential LP64 oneMKL 2026.3 JIT, under .NET 11. Eight columns run as four pairs. The new managed kernel loads more indices and distributes results to several output positions. We did not measure hardware counters or isolate a single cause of the slowdown.

Ordinary random inputs and a changed right-hand side on the same matrix gave maximum relative column 2-norm error under 7.73 × 10⁻¹⁵ against row-wise fused multiply-add. Scaling the first half of inputs by 2⁴⁰ raised worst error in the smaller outputs to 0.519% for Stage 8 and 0.208% for Stage 7. The method is sensitive to large imbalances.

### Exact integers

[Benchmark](stage8-integers.py) · [Initial timings](stage8-int.json) · [Second seed](stage8-repeat.json)

CPython 3.12.10, signed integers of the specified bit length, four balanced orders per case, one matrix per seed and fresh vectors in every round. Each of 112 outputs had to match independent row-wise sums of products. Full includes creating the plan, one application and releasing it. Apply times the multiplication immediately after setup. These timings do not cover compiled multiprecision libraries.

| Side | Bits | Run | Apply vs Stage 7 | Full vs Stage 7 | Full vs pair | Full vs direct |
|---:|---:|:---|---:|---:|---:|---:|
| 128 | 64 | Initial | 1.039× | 0.961× | 0.408× | 0.161× |
| 256 | 512 | Initial | 0.938× | 0.750× | 0.595× | 0.539× |
| 256 | 2048 | Initial | 0.982× | 0.945× | 0.982× | 1.079× |
| 256 | 4096 | Initial | 1.021× | 0.971× | 1.013× | 1.203× |
| 256 | 4096 | Repeat | 0.998× | 0.966× | 0.986× | 1.168× |
| 432 | 2048 | Initial | 1.033× | 0.998× | 1.004× | 1.121× |
| 432 | 2048 | Repeat | 0.995× | 0.952× | 0.985× | 1.095× |

For the two cases repeated with fresh data and changed timing order, the median of all eight full ratios was 1.186× direct at 256 rows and 1.101× at 432 rows, winning all eight in each case. Against Stage 7 it was 0.971× and 0.972× respectively, with only two wins each. Neither case clearly improved on the older pair formula.

## Reproduce

Use Python 3.12 and its standard library from the repository root. Seven Python test groups cover exact coefficient expansion, symbolic multiplication counts, complete and incomplete graphs, input validation, noncommuting entries, reuse and larger subsets. The standalone C# test covers every side from 6 to 128 with both widths and rebuilt and reused plans, for 984 comparisons. It uses PowerShell 7.7 with .NET 11.

```powershell
python -B stage8-proof.py
python -B stage8-check.py
pwsh -NoProfile -File ./stage8-smoke.ps1
```

For fresh timings use the [Stage 3 setup](STAGE3.md) on Windows x64 with AVX2, FMA, the pinned oneMKL binaries and Zig. Run each command separately. The mutable FP64 plan is for one caller at a time.

```powershell
python -B stage8-integers.py
python -B stage8-integers.py --repeat
pwsh -NoProfile -File ./stage8-host.ps1
python -B stage8-check.py --int stage8-int-local.json --repeat stage8-repeat-local.json --fp stage8-fp-local.json
```
