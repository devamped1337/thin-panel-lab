# Stage 2 · Four panel widths against Intel oneMKL JIT

**The 16-column kernel won all 200 fixed-input dimension scores on one i5-8350U.** Its median throughput advantage was 15.04%. It won both memory layouts at 193 sizes. Intel won seven individual aligned cases. The separate 36-size rotating experiment favored our kernel by 28.19% at the median.

[All 944 scores](stage2-scores.csv) · [Frozen plan](STAGE2-PLAN.md) · [Checker](stage2-check.cjs) · [Checked C# interface](NativePanel.cs)

| Columns | Fixed wins | Median gain | Won both fixed layouts | Rotating wins | Median gain |
|---:|---:|---:|---:|---:|---:|
| 4 | 149/200 | 1.52% | 110/200 | 19/36 | 0.31% |
| 12 | 183/200 | 2.70% | 154/200 | 30/36 | 2.41% |
| 16 | 200/200 | 15.04% | 193/200 | 36/36 | 28.19% |
| 32 | 195/200 | 7.91% | 172/200 | 36/36 | 18.10% |

All four widths passed the predeclared fixed-input test. Each won more than 100 of 200 dimensions and had a median ratio above one in both layouts. There were 727 wins and 73 losses in 800 primary comparisons. Every case used Intel's generated kernel successfully. The 4-column result is much weaker than the 16- and 32-column results, especially when the matrices change between calls.

![Four scatter plots of fixed-input throughput change. The 16-column advantage is largest in the highest size band.](stage2-grid.svg)

## How size affects the result

Each cell gives wins out of 40 and the median throughput gain for that band. The 16-column result rose to 35.11% in the largest band. At 32 columns, Intel won the combined scores at 244, 274, 393, 399 and 471. Four columns was effectively even in the 640–1023 band.

| Columns | 65–191 | 192–383 | 384–639 | 640–1023 | 1024–1535 |
|---:|---:|---:|---:|---:|---:|
| 4 | 31/40 · 1.52% | 35/40 · 2.27% | 31/40 · 2.50% | 20/40 · -0.02% | 32/40 · 1.37% |
| 12 | 31/40 · 1.28% | 39/40 · 2.94% | 39/40 · 3.37% | 38/40 · 2.69% | 36/40 · 2.58% |
| 16 | 40/40 · 6.55% | 40/40 · 12.83% | 40/40 · 11.87% | 40/40 · 22.43% | 40/40 · 35.11% |
| 32 | 40/40 · 6.55% | 38/40 · 4.88% | 37/40 · 4.93% | 40/40 · 24.51% | 40/40 · 16.74% |

For a concrete example, at n = 1009 and 16 columns with aligned starts, the median observed times were 1.172 ms for ours and 1.706 ms for Intel. For offset starts they were 0.931 and 1.283 ms. These are medians of the 24 individual timed batch averages per role in the real blocks for that layout. The main scoring rule uses paired ratios instead.

## How large is the timing variation?

The first two percentage columns give the real median gains at fixed inputs. Control medians show the signed change when both roles run identical code. The gap columns give the typical magnitude of the control discrepancy regardless of which role wins.

| Columns | Aligned | Offset | Fixed control | Fixed gap | Rotating control | Rotating gap |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 0.98% | 1.96% | -0.28% | 2.38% | -0.34% | 2.12% |
| 12 | 1.47% | 3.78% | 0.18% | 1.92% | -0.01% | 1.32% |
| 16 | 8.80% | 20.37% | 0.02% | 2.54% | 0.47% | 2.67% |
| 32 | 10.53% | 6.57% | 0.12% | 2.37% | 0.02% | 2.88% |

At 16 columns the fixed control split 100–100. Considering only blocks where our kernel ran first and last, the real kernel still won 199/200 with a 14.61% median gain. When it ran in the middle, it won 200/200 with a 16.00% gain. At 32 columns the two median gains were 8.39% and 8.72%.

By contrast, four rotating columns returned a 0.31% median gain with a 2.12% control gap. Changing block order alone moved that comparison from a 1.38% disadvantage to a 0.42% advantage. Treat that workload as a draw. No result here establishes a gain on another processor, a general matrix product, multiple threads or a complete application.

## Verification

- All 37,186,816 output values checked during the benchmarks matched the scalar fused reference bit for bit. Intel's largest observed relative Frobenius error was below 1.42e-16. Input hashes and output guards passed.
- The Node checker verified 120,832 individual clock readings across 1,888 cases. The separate Python audit reproduced the ratios in all 944 rows. Both use the archived timings.
- The application wrapper passed a separate test over 800 bindings, 7,854,720 exact integer outputs and 6,404 rejected calls.

## What actually ran

We used the [same size list](stage1-grid.json) as Stage 1. The dimensions span 67 to 1533 and include 50 primes, 50 odd composites, 50 even numbers congruent to 2 modulo 4 and 50 multiples of 4. They are known sizes. The panel widths are new. The [test plan](STAGE2-PLAN.md) fixed the tile shapes and scoring before timings.

For each size n and width w the operation is row-major FP64 C[n,w] = A[n,n] × B[n,w], with no input packing or output accumulation. [stage2.py](stage2.py) emits one Windows x64 kernel per shape. Full tiles use twelve AVX2 vector sums and a four-step inner loop. All tails use only the remaining terms and rows.

| Width | Full tile | Inner step |
|---:|---|---|
| 4 | 12 rows × 4 columns | Reuse one B vector over twelve broadcasts from A |
| 12 | 4 rows × 12 columns | Reuse three B vectors over four broadcasts |
| 16 | 3 rows × 16 columns | Keep three broadcasts live and stream four B vectors |
| 32 | Two 3 × 16 tiles | Return to the same three A rows for the second half of B |

The kernels evaluate ordinary dot products. At each fixed width, the work is quadratic in n. The measurements compare specific implementations and cannot attribute a speed difference to one instruction or establish an algorithmic breakthrough.

The runs used one Core i5-8350U, Windows x64, PowerShell 7.7.0, .NET 11.0.0 and Intel oneMKL 2026.3 build 20261215, sequential LP64. [Stage2.cs](Stage2.cs) checks numerical results before timing. The comparison times prebound native calls and batch loops on identical pointers. It excludes allocation, compilation, Intel JIT setup and disposal, warm-up and result validation. It also excludes the application wrapper below. The system was not isolated from other laptop activity.

Each size gets one layout with all matrix starts on 64-byte boundaries and one with A/B/C at 8/24/56 bytes modulo 64. These describe the first entries, not every row. Layouts use the same random values. The second pass swaps layouts and reverses both width and case order. Fixed cases reuse one set of buffers. The rotating cases cycle through enough distinct A matrices to reach at least 24 MiB, each with its own B and C. The rotation sample overlaps the fixed sample and is reported separately.

Each case has 12 real blocks and four identical-code control blocks in shuffled order. Half of each group times our kernel, Intel, Intel and our kernel. The other half reverses the order. Controls use our own delegate in both roles. The runner doubles repetitions toward 0.8 ms per slot, capped at 8192, using the faster calibration time. Stage 1 used a longer 1.3 ms target. A single product may already take longer than either target. No outliers were removed.

A block ratio is the sum of Intel ticks divided by the sum of our ticks. Take the median ratio within a layout and the geometric mean of the two layout ratios for one dimension. The tables weight all dimensions equally. A ratio of 1.20 means 20% more products per second, equivalent to about 16.7% less time. The identical-code control gap uses the larger of the control score and its reciprocal, minus one. Four control blocks give less precise estimates than the 12 real blocks. These are descriptive statistics on a shared machine.

## Reproduce

From the repository root, check the saved data with recent Node.js and Python 3.10 or newer. The Python audit recomputes every CSV ratio directly from the order codes and ticks. Neither checker can verify machine state or numerical correctness from timing files alone.

```powershell
node stage2-test.cjs
node stage2-check.cjs --detail
python stage2-audit.py
python stage2-plot.py
```

For the native runs, use Windows x64 with AVX2 and FMA and PowerShell 7.7. The fetch scripts verify pinned downloads. Use one fresh process per width and pass. The default output prefix is `stage2-local`. Choose a new prefix for additional runs.

```powershell
python fetch-zig.py
python fetch-mkl.py
pwsh -NoProfile -File ./build-stage2.ps1
pwsh -NoProfile -File ./test-panel.ps1
foreach($p in 1,2){
  $widths=if($p -eq 1){4,12,16,32}else{32,16,12,4}
  foreach($w in $widths){
    pwsh -NoProfile -File ./run-stage2.ps1 -Width $w -Pass $p
    if($LASTEXITCODE){throw "Failed width $w pass $p"}
  }
}
node stage2-check.cjs stage2-local --detail
node stage2-check.cjs stage2-local --csv > stage2-local.csv
```

### Use a compiled kernel

[NativePanel.cs](NativePanel.cs) checks the platform, requested shape, input lengths and output aliasing. Load the locally built DLL once and keep the bound delegate. The module stays loaded for the process lifetime. Intel oneMKL is only needed for comparisons. The default DLL covers the 200 sizes at the four new widths. The raw assembly exports require valid pointers and exact lengths.

```powershell
Add-Type -Path (Join-Path $PWD 'NativePanel.cs') -CompilerOptions '/unsafe','/optimize+'
$lib=[NativePanel]::new((Join-Path $PWD 'blas-deps/stage2/stage2.dll'))
$f=$lib.Bind(340,16)
$a=[double[]]::new(340*340)
$b=[double[]]::new(340*16)
$c=[double[]]::new(340*16)
$a[0]=2
$b[15]=21
$f.Invoke($a,$b,$c)
$c[15]  # 42
```

### Raw samples

Each file contains 118 cases, with clock frequency, repetition counts, order codes, individual tick totals, errors and CPU, DLL and library metadata. Codes 0 and 1 indicate our kernel outside or inside the block. Codes 2 and 3 give the corresponding controls.

| Width | First pass | Reversed pass |
|---:|---|---|
| 4 | [A](stage2-raw-4-1-1.json) · [B](stage2-raw-4-1-2.json) | [A](stage2-raw-4-2-1.json) · [B](stage2-raw-4-2-2.json) |
| 12 | [A](stage2-raw-12-1-1.json) · [B](stage2-raw-12-1-2.json) | [A](stage2-raw-12-2-1.json) · [B](stage2-raw-12-2-2.json) |
| 16 | [A](stage2-raw-16-1-1.json) · [B](stage2-raw-16-1-2.json) | [A](stage2-raw-16-2-1.json) · [B](stage2-raw-16-2-2.json) |
| 32 | [A](stage2-raw-32-1-1.json) · [B](stage2-raw-32-1-2.json) | [A](stage2-raw-32-2-1.json) · [B](stage2-raw-32-2-2.json) |
