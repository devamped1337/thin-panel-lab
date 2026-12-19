# Eight columns against Intel’s prepared JIT

On one Core i5-8350U, the native U4 kernel won **53 of 56** paired cases against the Intel oneMKL JIT. Its median speedup was **1.0254×**. The same test with identical code on both sides split 28–28 with a median ratio of 0.9999. The previous [C# experiment](TUNED.md) had put Intel ahead by 3.8%.

This measures one thread, double precision, row-major `C = A × B`, with A square and B exactly eight columns wide. All eight dimensions were fixed before the native runs. Treat the result as a small local advantage on this workload. It says little about wider products, other CPUs or end-to-end application time. The arithmetic still takes quadratic work for eight columns.

## What changed

The generated C# loop sometimes moved a high-half result back to its accumulator after an FMA in the 1024-row method. [native8.py](native8.py) assigns each of six rows two permanent four-double accumulators. A step loads eight entries of B once and broadcasts one entry of A per row. Two fused multiply-adds per row update the low and high halves in place. U4 processes four steps per iteration in increasing inner-index order. If needed, one or two four-row groups finish the product without recomputing rows.

We also built a version that routes the high half through a temporary register on three of every four steps. U4 beat that version in 80/112 cases at a median 1.0468×. This tests the cost of a similar instruction pattern. Other differences from C# include loop structure, layout and tail handling, so the experiment cannot assign the entire gain to register copies.

## Paired follow-up

Each case uses one size, one seed and one input reuse policy. Fixed cases reuse one A and B. Rotating cases cycle through enough A matrices to cover at least 24 MiB, each with a different B and output buffer. Rotation starts at 256. All methods see the same buffers within a case.

| Cases | U4 wins | Median Intel time / U4 time | Identical-code wins |
|---|---:|---:|---:|
| First process, seeds 59031 and 59132 | 27/28 | 1.0251 | 14/28 |
| Second process, seeds 71498 and 71599 | 26/28 | 1.0254 | 14/28 |
| Both processes | 53/56 | 1.0254 | 28/56 |
| Fixed inputs | 29/32 | 1.0285 | 13/32 |
| Rotating inputs | 24/24 | 1.0214 | 15/24 |

The last two rows partition the combined result. Intel won three fixed cases, at 64 (seed 59031), 1000 (71498) and 256 (71599). At 1024 U4 won 8/8 with a median 1.0382× speedup.

[NativePairs.cs](NativePairs.cs) shuffles 48 blocks per case. Codes 0 and 1 time U4–Intel–Intel–U4 and the reverse, 12 times each. Codes 2 and 3 keep the same scoring rules and give both roles to the same U4 delegate. Each sample is a batch average in milliseconds per product. For each block divide the sum of Intel's two times by the sum of U4's two times. Take the median of 24 ratios per case, then the median across cases with equal weights. A ratio above one favors U4. The control uses the same calculation, treating one U4 role as Intel.

Order still matters. U4 won 45/56 using only blocks where it ran first and 39/56 where it ran second. The median control gap, measured as the larger of a case ratio and its reciprocal minus one, was 1.21%. Balancing order reduces sensitivity to gradual drift. The cases share hardware and timings can move together. Win counts are descriptive and small individual differences are uncertain.

## Earlier six-way comparison

[NativeMatch.cs](NativeMatch.cs) ran four processes with eight seeds in all. In each case it cycled six methods through all six positions over 24 rounds. U4 was the default before timing. A second slot ran the very same delegate. The following ratios divide each comparator's median time by the first U4 slot's median, then take the median across cases.

| Comparator | U4 wins | Median speedup |
|---|---:|---:|
| Tuned8 C# | 88/112 | 1.0638× |
| Intel prepared JIT | 77/112 | 1.0292× |
| Native copy variant | 80/112 | 1.0468× |
| Native eight-step unroll | 66/112 | 1.0118× |

The duplicate U4 slot beat Intel 74/112 at 1.0137×. Both slots beat Intel in 57 cases and both lost in 18. Their median gap was 3.62%. Pooling all 48 U4 timings within each case gave 74/112 at 1.0280×. The last process alone favored Intel slightly under pooling (12 U4 wins in 28, ratio 0.9951). This variation prompted the fresh paired tests above. Neither experiment picks the faster U4 slot or the best variant per size.

## Correctness and timing boundary

The standalone test compared 120,576 values across all three variants and eight sizes against scalar `Math.FusedMultiplyAdd` bit for bit. It also checked input preservation and 170 invalid calls. The six-way runner checks small integers against a scalar product for every size and seed. Both runners check native outputs bitwise against Direct8 on finite random data and require Intel's relative Frobenius error below 1e-11. The maximum Intel error observed across the two experiments was below 1.1e-16. These checks do not cover all floating-point inputs.

The laptop ran Windows x64, PowerShell 7.7.0, .NET 11.0.0 and oneMKL 2026.3 build 20261215, sequential LP64. [MklMatch.cs](MklMatch.cs) checks library hashes and thread count. Only successful JIT creation with status zero is accepted. The clock includes the managed calls, pinning, native transitions, output stores and U4 argument checks. It excludes build, load, binding, Intel plan creation and disposal, allocation of input/output arrays, validation of numerical results and warm-up. No CPU isolation is assumed.

## Reproduce

From the repository root, Node.js alone can check the saved timings.

```sh
node native-check.cjs
```

The checker reads [six-way part 1](native-samples-1.json), [part 2](native-samples-2.json), [paired run 1](native-pairs.json) and [run 2](native-pairs-2.json). It checks coverage, timing counts, numerical error fields and library settings, recomputes medians and prints speedups as percentages. It cannot authenticate the machine or rerun numerical checks from timings alone.

To build and test, use Windows x64 with AVX2 and FMA, Python 3.10+ and PowerShell 7.7. The fetch scripts download pinned wheels into a local workflow. Only the required toolchain and runtime files are extracted under the ignored `blas-deps` directory. The native DLL has no Intel dependency.

```powershell
python fetch-zig.py
pwsh -NoProfile -File ./build-native.ps1
pwsh -NoProfile -File ./test-native.ps1
```

Use [Native8.cs](Native8.cs) with the DLL you built. Load it once per process and reuse the delegate. The DLL stays resident. The wrapper accepts exactly sized arrays with a separate output. Raw exports assume valid pointers and dimensions.

```powershell
Add-Type -Path (Join-Path $PWD 'Native8.cs') -CompilerOptions '/unsafe','/optimize+'
$lib=[Native8]::new((Join-Path $PWD 'blas-deps/native8/native8.dll'))
$f=$lib.Bind(128,'u4')
$a=[double[]]::new(128*128)
$b=[double[]]::new(128*8)
$c=[double[]]::new(128*8)
$a[0]=2
$b[0]=21
$f.Invoke($a,$b,$c)
$c[0]  # 42
```

For the full comparison, run each process separately with unused output filenames. The second seed in each process adds 101 and reverses case order.

```powershell
python fetch-mkl.py
foreach ($s in 41723,62106,83717,28440) {
  pwsh -NoProfile -File ./run-native.ps1 -StartSeed $s -OutFile "six-$s.json"
  if ($LASTEXITCODE) { throw "Six-way run failed" }
}
foreach ($s in 59031,71498) {
  pwsh -NoProfile -File ./run-pairs.ps1 -StartSeed $s -OutFile "pair-$s.json"
  if ($LASTEXITCODE) { throw "Paired run failed" }
}
node native-check.cjs six-41723.json six-62106.json six-83717.json six-28440.json pair-59031.json pair-71498.json
```
