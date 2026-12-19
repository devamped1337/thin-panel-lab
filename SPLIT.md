# Seven products, eight products or a faster direct loop?

**For one panel, use [Direct8.cs](Direct8.cs) on this machine.** Its unrolled loop beat the previous Direct4 in all 30 single-panel cases with a median speedup of 1.330×. The seven-product split saved work against an ordinary eight-product split, yet even with matrix setup done in advance it lost all 30 single-panel cases to the unrolled loop.

Each panel has eight columns. These single-threaded results are for an Intel Core i5-8350U, .NET 11.0.0, PowerShell 7.7.0 and double precision. The benchmark compares the kernels in this repository. It does not benchmark vendor BLAS or a GPU.

## Use the standalone routine

Add [Direct8.cs](Direct8.cs) to a C# project with unsafe compilation enabled, or run this example from the repository in a fresh PowerShell process.

```powershell
Add-Type -Path (Join-Path $PWD 'Direct8.cs') -CompilerOptions '/unsafe','/optimize+'
$n = 128
$a = [double[]]::new($n*$n)
$b = [double[]]::new($n*8)
$c = [double[]]::new($n*8)
for ($i=0; $i -lt $n; $i++) { $a[$i*$n+$i] = 2 }
$b[0] = 21
[ThinDirect8]::Multiply($n,$a,$b,$c)
$c[0] # 42
```

Supply row-major arrays of exactly n², 8n and 8n doubles. The routine overwrites the output and requires a distinct output buffer. It needs no matrix packing or scratch arrays. On processors with AVX and FMA, positive multiples of four use a four-row kernel that processes two successive terms per iteration. The order of accumulation is unchanged. Other sizes and processors use a scalar fused loop.

## What changed the result?

The [benchmark](Split.cs) runs each of eight methods on the same inputs. Direct4 and Direct6 are the previous four- and six-row controls. Unroll2 is the direct kernel in Direct8.cs. Joint shares each matrix broadcast across two panels and falls back to Direct4 for one panel. Across processes every panel for four output rows before advancing through the matrix.

The two block algorithms split the matrix in half along each axis. A single eight-column panel becomes two four-column halves. With multiple panels, two eight-column panels form the two halves of a wider product, so the inner loop can use the full eight-column kernel. Both algorithms split the right input, run the same leaf kernels and recombine outputs. The conventional version computes eight products. Strassen–Winograd computes seven, saving one eighth of the products at the cost of additional sums.

The seven-product variant stores four m × m matrix combinations for m = n/2. That adds n² doubles, or 8 MiB at n = 1,024, plus linear workspace. The cached time includes right-panel preparation, multiplications and recombination. The inclusive time also builds the matrix combinations once per batch. Allocation, validation and input generation are outside all timings.

| Panels per batch | Unroll2 beats Direct4 | Seven beats eight, cached | Seven beats Unroll2, cached | Seven beats Unroll2, including setup |
|---:|---:|---:|---:|---:|
| 1 | 30/30 | 26/30 | 0/30 | 0/30 |
| 2 | 30/30 | 20/30 | 7/30 | 0/30 |
| 8 | 28/30 | 24/30 | 15/30 | 3/30 |
| All | 88/90 | 70/90 | 22/90 | 3/90 |

Across 90 cases the median Direct4 / Unroll2 time ratio was **1.312×**. Unroll2 also beat Direct6 in 88/90 cases, with a median ratio of 1.258×. It was fastest of all eight methods in 49/90 cases, including 28/30 for a single panel. Different methods won on larger batches.

At eight panels the cached seven-product method beat Direct4 in 30/30 cases. Against Unroll2 it split the results evenly, with a median Unroll2 / seven ratio of 0.995. Using only the old baseline would overstate the case for the split.

### One 1,024 × 1,024 matrix and one 1,024 × 8 panel

Median milliseconds per product. Absolute time varied substantially between passes. All comparisons use ratios within the same case.

| Seed | Direct4 | Unroll2 | Seven cached | Seven including setup |
|---:|---:|---:|---:|---:|
| 61033 | 1.005 | 0.756 | 1.817 | 3.922 |
| 61134 | 1.038 | 0.863 | 1.521 | 3.335 |
| 75314 | 1.911 | 1.447 | 2.810 | 5.568 |
| 75415 | 2.036 | 1.590 | 3.020 | 5.561 |
| 86427 | 0.935 | 0.739 | 1.593 | 3.541 |
| 86528 | 0.824 | 0.660 | 1.791 | 3.830 |

## Checks and replication

Each pass used two seeds, five matrix sizes, three panel counts, eight methods and 16 rounds. Each method occupied each timing slot twice. The order of sizes and counts reversed on the second seed. All times are milliseconds per batch, averaged over the recorded number of repetitions. The summary uses the median of the ratios of within-case medians.

An exploratory six-method run prompted the addition of Joint and Across and changes to JIT inlining controls. It is excluded from the eight-method comparison. The [archive](split-samples.json) contains all three eight-method passes, totalling 11,520 timing observations. Passes 1 and 2 called Leaf8 internally. For pass 3 the same kernel moved into Direct8.cs and the direct benchmark called the checked public API. That pass alone beat Direct4 in 28/30 cases at a median 1.307×, including 10/10 for one panel. The current runner uses the public API on every pass. The measurements compare complete implementations, so they cannot isolate the contribution of unrolling from JIT code generation.

All five direct schedules matched Direct4 bitwise on the random cases. Each split was compared with Direct4 panel by panel. The largest relative Frobenius error was 2.63 × 10⁻¹⁵. Six additional sizes per seed and three panel counts were checked against scalar integer multiplication before timing. These bounded, balanced inputs do not establish general numerical stability.

Run each PowerShell command in its own process. The [standalone test](test-direct8.ps1) checked 20,160 output values across 20 sizes plus ten invalid calls. It also passed with hardware intrinsics disabled. The [Node checker](split-check.cjs) checks saved timing coverage and medians, then recomputes the comparisons. It accepts either the archive or a fresh runner file.

```powershell
node split-check.cjs
pwsh -NoProfile -File ./test-direct8.ps1
pwsh -NoProfile -File ./run-split.ps1 -StartSeed 61033 -OutFile local-a.json
pwsh -NoProfile -File ./run-split.ps1 -StartSeed 75314 -OutFile local-b.json
pwsh -NoProfile -File ./run-split.ps1 -StartSeed 86427 -OutFile local-c.json
node split-check.cjs local-c.json
```

To exercise the fallback in a child process, set DOTNET_EnableHWIntrinsic to 0 for that process before launching PowerShell. The [previous experiment](REGISTERS.md) covers the separate paired identity, its error tests and the original direct controls.
