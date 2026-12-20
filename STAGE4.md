# Stage 4 · Single-precision panel multiplication

**On this Core i5-8350U, the 32-column FP32 kernel beat the faster Intel FP32 method at all 24 combined size scores, with a median throughput gain of 6.25%.** It won 23 of those sizes in both runs. Across all five widths we won 57/120, with a median change of −0.15%. At 12 and 16 columns the measurements were essentially even.

Using FP32 instead of the prior FP64 implementation raised median throughput by **1.92×** across the 120 shapes. That comparison changes precision. The inputs began as floats and no conversion time was charged. Consider FP32 only when its rounding error is acceptable.

[Plan fixed before timing](STAGE4-PLAN.md) · [All scores](stage4-scores.csv) · [Summary](stage4-summary.json) · [Calibration profile](stage4-profile.json) · [C# binding](FloatPanel.cs)

## Main comparison

Each Intel comparison takes the better of ordinary single-threaded oneMKL SGEMM and the prepared SGEMM JIT separately for each size, run and layout. The combined score weights both layouts and both runs equally. Positive changes mean higher throughput for our kernel.

| Columns | Wins vs faster Intel | Median vs faster Intel | Run 1 | Run 2 | Speedup vs Stage 3 FP64 |
|---:|---:|---:|---:|---:|---:|
| 4 | 4/24 | −1.21% | −1.25% | −0.87% | 1.20× |
| 8 | 3/24 | −1.62% | −2.05% | −1.35% | 1.76× |
| 12 | 13/24 | +0.42% | −0.11% | +0.17% | 1.75× |
| 16 | 13/24 | +0.15% | −0.37% | +0.25% | 2.17× |
| 32 | 24/24 | +6.25% | +7.79% | +4.36% | 2.21× |
| All | 57/120 | −0.15% | −0.45% | +0.05% | 1.92× |

Medians of combined scores need not fall between the individual run medians. Against ordinary SGEMM alone the result was 120/120 and +38.02%. The JIT is a much stronger comparator. All 480 main evaluation cases had successful Intel JIT creation. No fallback contributed to the results.

The tuning threshold kept the direct four-step FP32 design for 29 of 30 width, size-band and alignment combinations. Only large four-column panels with an offset B address switched to 14 rows. That change won seven of its eight combined size scores against direct. The other 112 shapes are exact ties by design. The **32-column result comes from the direct FP32 kernel**. In that comparison, even the second timing of the identical direct implementation won 23/24 against Intel with a median gain of 5.27%.

The median magnitude of timing differences when direct and selected used the same pointer was 1.49% per layout and run. This is a noise check, not a confidence interval. Small wins should be interpreted cautiously.

## Separate narrow-panel follow-up

The 14-row option showed small consistent training improvements that usually fell below the 3% selection threshold. After the main trial we compared it to direct on 30 additional dimensions excluded from both the earlier 200-size grid and the Stage 3 split. Only the two narrow widths were tested, once per layout. This did not modify the main profile or main scores.

| Columns | Wins vs direct FP32 | Median vs direct | Wins vs faster Intel | Median vs faster Intel |
|---:|---:|---:|---:|---:|
| 4 | 27/30 | +2.55% | 17/30 | +0.14% |
| 8 | 27/30 | +2.41% | 18/30 | +0.39% |

This improved our direct code on 54/60 comparisons. The lead over Intel is too small to call reliable. [narrow4.py](narrow4.py) can build this version explicitly. [Raw follow-up ticks](stage4-narrow.json) include all 120 cases.

## Build and use

Use Windows x64 with AVX2, FMA, Python 3.10+ and PowerShell 7.7 from the repository root. The local assembler is pinned. Calibration and deployment require no Intel library. Only the evaluation uses oneMKL. Use fresh output paths for every build.

```powershell
python fetch-zig.py
python -B stage4.py tune
python -B stage4.py build --sizes 1009 --widths 32 --out blas-deps/stage4/demo
python -B narrow4.py build --sizes 1009 --out blas-deps/stage4/wide-rows
```

The first build uses the measured profile. The second generates 14-row kernels for widths 4 and 8. Both work with the same wrapper. The main build accepts multiple sizes from 12 to 8192. Omit widths to build all five. Outside 64–1535 it uses direct. Run `python -B stage4.py tune --refresh` for fresh measurements. Cached profiles depend on processor identity, runtime and code. Hybrid core placement, power mode and thermal changes can still affect them.

Load a trusted build once per process. The wrapper checks the CPU, supported shapes, lengths and output aliasing. It selects the schedule from the B address after pinning each array. Raw exports assume valid pointers. The DLL stays loaded for the process lifetime.

```powershell
Add-Type -Path (Join-Path $PWD 'FloatPanel.cs') -CompilerOptions '/unsafe','/optimize+'
$lib=[FloatPanel]::new((Join-Path $PWD 'blas-deps/stage4/demo'))
$f=$lib.Bind(1009,32)
$a=[single[]]::new(1009*1009)
$b=[single[]]::new(1009*32)
$c=[single[]]::new(1009*32)
$a[1008]=2
$b[1008*32+31]=21
$f.Invoke($a,$b,$c)
$c[31]  # 42
```

## Implementation and accuracy

[floatgen.py](floatgen.py) emits AVX2 fused multiply-add instructions in increasing inner-index order. Each vector holds eight floats. The four-column kernel uses four lanes, and the 12-column direct kernel uses eight lanes plus a four-lane tail. No padded rows are required. The full direct tiles are 12×4, 12×8, 6×12, 6×16 and 3×32. Other choices change unrolling, row count, blocking or tile shape.

[Stage4.cs](Stage4.cs) checks every candidate against an ordered scalar `MathF.FusedMultiplyAdd` reference bit for bit before timing. It also computes a double-precision reference using the same float inputs. The maximum observed relative Frobenius error of our FP32 code in the main evaluations was **7.14 × 10⁻⁷** rounded to three significant figures. Input hashes and output guards passed. The tests used finite random values near [−1,1]. No universal error bound, ill-conditioned workload guarantee or claim about model accuracy follows from this test.

The deployment tests covered 95 bindings, 623,952 exact outputs, 764 rejected calls and one mismatched CPU manifest. Separate 1009-row builds of the calibrated and narrow variants passed the example product. Checks include term remainders, panel tails, block boundaries and out-of-band sizes.

## Timing design

The system used Windows x64, Core i5-8350U, PowerShell 7.7.0, .NET 11.0.0 and oneMKL 2026.3 build 20261215, sequential LP64. All timings reuse the same input pair within a case. The comparison includes prebound native calls and output stores. It excludes compilation, JIT plan creation and disposal, setup, validation, conversion and managed wrapper checks. These are CPU kernel timings, with no measurements of GPU, model or application speed.

- The [size split](stage3-grid.json) has six training and eight test sizes in each of three bands. These sizes were known from FP64. None of the test sizes were used to select the FP32 schedules. The FP64 comparator uses the archived [Stage 3 profile](stage3-profile.json) for this CPU.
- Each training case includes eight designs across 16 rounds, with each design twice in each position. For each width, band and B alignment the fastest eligible median ratio wins. A candidate needs at least five of six wins and a median ratio of at least 1.03 over direct.
- The main test has two separate processes with fresh data and reversed dimension order. In bytes modulo 64, A/B/C starts are 0/0/0 and 4/12/28 in the first run, then 28/32/52 and 0/44/0. All FP32 competitors use identical pointers. The FP64 comparator has its own double-aligned copies.
- Each evaluation case uses ten shuffled mirrored blocks of five methods. Add the two times per method in a block, divide comparator time by candidate time and take the median across blocks. Take the smaller Intel ratio within a layout. Combine layouts and runs by geometric mean, then report medians over shapes. No outliers were removed.

## Replay

```powershell
node stage4-check.cjs
python -B float_report.py
python -B narrow4.py check
```

The independent Node replay checked 71,040 timing samples, 30 decisions, 120 combined scores and five deliberately corrupted logs. The Python replay reconstructs the profile and the main tables. The separate narrow experiment adds 12,000 timings. Logs alone cannot rerun numerical checks or establish hardware conditions.

| Raw measurements | Files |
|---|---|
| Training | [1](stage4-train-1.json) · [2](stage4-train-2.json) · [3](stage4-train-3.json) |
| Test | [1](stage4-test-1.json) · [2](stage4-test-2.json) · [3](stage4-test-3.json) · [4](stage4-test-4.json) |
| Repeat | [1](stage4-repeat-1.json) · [2](stage4-repeat-2.json) · [3](stage4-repeat-3.json) · [4](stage4-repeat-4.json) |

To generate fresh data, run the build prerequisites above and then the following.

```powershell
python fetch-mkl.py
pwsh -NoProfile -File ./test-stage4.ps1
python -B stage4.py evaluate --out blas-deps/stage4/new-study
python -B narrow4.py run --out blas-deps/stage4/new-narrow.json
```
