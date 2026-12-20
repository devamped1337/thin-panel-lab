# Stage 3 · CPU-specific panel generation

**At 32 columns, the selected kernels beat our previous design on 23 of 24 held-out sizes.** Median throughput improved by 10.25% over the fixed design and by 19.26% over Intel's prepared oneMKL JIT on one Core i5-8350U. At four columns the only change helped on just one of eight sizes. The profile below preserves that mistake.

[Training plan](STAGE3-PLAN.md) · [CPU profile](stage3-profile.json) · [All 120 scores](stage3-scores.csv) · [Summary](stage3-summary.json) · [Build script](stage3.py)

## Results on sizes excluded from calibration

Each score combines an aligned run with a deliberately offset run. A win means a ratio above one. A positive percentage means higher throughput. For example, a ratio of 1.10 means 10% more products per second.

| Columns | Selected vs previous, wins / ties / losses | Median gain vs previous on changed sizes | Wins vs Intel JIT | Median gain vs Intel JIT |
|---:|---:|---:|---:|---:|
| 4 | 1 / 16 / 7 | −1.29% | 15/24 | 1.21% |
| 8 | 0 / 24 / 0 | Unchanged | 24/24 | 3.17% |
| 12 | 0 / 24 / 0 | Unchanged | 24/24 | 2.54% |
| 16 | 0 / 24 / 0 | Unchanged | 24/24 | 15.23% |
| 32 | 23 / 0 / 1 | 10.25% | 24/24 | 19.26% |

The tuner changed 32 of 120 shapes, winning 24 and losing eight with an 8.01% median gain on that subset. **Across all 120 shapes the median improvement over our earlier code was zero.** For 88 unchanged shapes both slots ran the same delegate. These are exact ties by design. The median magnitude of their timing discrepancy was 0.68%.

The selected kernels beat Intel in 111/120 comparisons, at a median gain of 4.04%. The previous kernels beat Intel in 110/120, at a median gain of 3.69%. All Intel plans used the JIT successfully. The largest benefit came from one width. The study covers fixed inputs, FP64 and one thread on one machine. These numbers do not establish an improvement for other processors or applications.

### Where blocking helped

At 32 columns, the new code splits the inner sum into chunks. It processes a slice of B across all rows before moving on to the next slice. Each pass stores the partial sums in C and the next pass reloads them, preserving the fused summation order. A smaller active slice of B may improve cache reuse. Hardware counters were not collected, so the measurements cannot isolate that mechanism.

| Size band | Terms per chunk | Median gain vs fixed | Aligned only | Offset only | Median gain vs JIT |
|---|---:|---:|---:|---:|---:|
| 64–255 | 64 | 9.05% | −0.29% | 18.61% | 16.63% |
| 256–767 | 64 | 8.38% | −3.94% | 21.63% | 14.61% |
| 768–1535 | 128 | 35.15% | 34.15% | 36.15% | 61.81% |

Each band contains eight held-out sizes. The kernel won both layouts at 11/24 sizes. It won 11 aligned cases and 23 offset cases. The combined score at n = 72 fell 4.11% below the previous kernel. For aligned workloads in the first two bands, the combined score overstates the benefit.

The four-column decision is a useful warning about calibration. An eight-step unroll won four of six training sizes in the largest band with a median gain of 2.60%. It lost seven of eight fresh sizes. For deployments focused on large four-column products, keeping the previous fixed design is reasonable. The archived profile and test results retain the original choice.

## Build on a Windows x64 machine

Requires AVX2, FMA, Python 3.10+ and a recent PowerShell 7 with .NET intrinsics. The test machine used PowerShell 7.7 and .NET 11. Run from the repository root. Intel libraries are only needed for the comparison. The local Zig toolchain is the pinned one from Stage 2.

```powershell
python fetch-zig.py
python -B stage3.py tune
python -B stage3.py build --sizes 1009 --widths 32 --out blas-deps/stage3/demo32
```

Build automatically calibrates on a cache miss. Supply multiple sizes or widths separated by spaces. Omit widths for all five. Choose an unused output directory. The generated DLL contains only the requested shapes. Read the accompanying manifest for the chosen schedules. The previous fixed schedule is used for supported sizes outside the calibrated range (12–63 and 1536–8192).

[CpuPanel.cs](CpuPanel.cs) checks host features, CPU model and signature, compiled shape, array lengths and output aliasing. Load your own trusted build once per process. The module remains resident while bound delegates can be used. This example exercises the last term and final column of the blocked kernel.

```powershell
Add-Type -Path (Join-Path $PWD 'CpuPanel.cs') -CompilerOptions '/unsafe','/optimize+'
$lib=[CpuPanel]::new((Join-Path $PWD 'blas-deps/stage3/demo32'))
$f=$lib.Bind(1009,32)
$a=[double[]]::new(1009*1009)
$b=[double[]]::new(1009*32)
$c=[double[]]::new(1009*32)
$a[1008]=2
$b[1008*32+31]=21
$f.Invoke($a,$b,$c)
$c[31]  # 42
```

Calibration lives under the ignored `blas-deps/stage3` directory. The cache key covers CPU signature, model, runtime and source files. A cache hit replays the training decisions before use. Run `python -B stage3.py tune --refresh` to recalibrate. A CPU name and signature cannot distinguish power plans, thermal conditions or different cores on a hybrid processor. This version has one profile per matching host configuration. It requires local calibration on other CPUs.

## How the selection works

[panelgen.py](panelgen.py) uses the actual prior [8-column](stage1.py) and [other-width](stage2.py) emitters for the fixed option. Alternatives use two or eight inner steps per iteration, fewer rows per tile, or either of two block lengths. The block64 and block128 options use half as many terms below n = 256.

- The [grid](stage3-grid.json) has 18 training and 24 held-out dimensions. None appear in the earlier 200-size grid. Training and test sizes occupy the same three bands. A/B/C start at 0/0/0 or 8/24/56 bytes modulo 64 with identical logical data.
- Each training case uses 12 balanced rounds of six candidates. A challenger must beat the prior design at least four times out of six in a band and achieve a median throughput ratio of at least 1.02. The highest eligible median wins. Otherwise the fixed design remains. Eleven of 15 decisions stayed fixed.
- The [runner](Stage3.cs) checks outputs against scalar fused multiply-adds, fills outputs with NaNs before checking, and checks input hashes and output guards. Each timing uses a prebound pointer. Calibration doubles the batch count towards 0.9 ms per slot based on the previous kernel. Setup, assembly, plan creation and numerical checks are outside the timed region.
- Each held-out case uses all six orders of fixed, selected and Intel twice. Each block runs its three methods forward then backward. Divide the two summed times for a comparator by the two summed times for the selected kernel. Take the median over 12 blocks, the geometric mean over layouts and the median over dimensions. Keep repeated-code timings as controls. No timing outliers were removed.

## Verification

Run the portable checks without compiling assembly. The Node implementation independently reconstructs the schedule, 15 decisions and score summaries. The Python tests exercise cache identity, simulated timing changes, bad samples, fallback handling and replay.

```powershell
node stage3-check.cjs
python -B stage3-replay-test.py
```

The archive contains [training A](stage3-train-1.json), [training B](stage3-train-2.json), [test A](stage3-test-1.json) and [test B](stage3-test-2.json). All 30,240 timing samples were included. Across 180 training and 240 evaluation cases the native kernels matched scalar fused arithmetic bitwise. The maximum Intel relative Frobenius error was below 1.26e-16. Archive checks can verify scoring but cannot rerun the numerical tests from ticks alone.

To rerun the boundary tests and Intel comparison locally, choose a fresh evaluation directory.

```powershell
pwsh -NoProfile -File ./test-stage3.ps1
python fetch-mkl.py
python -B stage3.py evaluate --out blas-deps/stage3/new-study
node stage3-check.cjs blas-deps/stage3/new-study
node stage3-check.cjs blas-deps/stage3/new-study --csv > stage3-local.csv
```

The standalone test covered 95 bindings, 623,952 exact integer outputs, 764 invalid calls and a mismatched CPU manifest. It exercises block boundaries and one-, two- and three-term remainders. Only the i5-8350U was measured. Synthetic identity and timing tests check program behaviour, not performance on another processor.
