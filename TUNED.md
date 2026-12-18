# How close can a six-row loop get to Intel’s generated kernel?

**Try [SixRows.cs](SixRows.cs) with [Direct8.cs](Direct8.cs) first.** This pair needs no generator or Intel library. In a follow-up on one i5-8350U, SixRows beat Direct8 in all 56 cases, with a 1.20× median speedup. Its median time was 1.1% higher than the version tuned separately for each size. For a job that already uses Intel oneMKL and can reuse a generated kernel, Intel retained the overall lead.

## Run the compact version

Compile the two files with unsafe code enabled. Each array holds row-major doubles. Use a positive square side n and a separate output array. SixRows handles multiples of four starting at eight, and delegates other sizes or CPUs without AVX and FMA to Direct8. A final incomplete group of six rows is recomputed from the beginning of those rows, without reading any previous output.

```powershell
$src = foreach ($f in 'Direct8.cs','SixRows.cs') { Join-Path $PWD $f }
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$n = 128
$a = [double[]]::new($n*$n)
$b = [double[]]::new($n*8)
$c = [double[]]::new($n*8)
for ($i=0; $i -lt $n; $i++) { $a[$i*$n+$i] = 2 }
$b[0] = 21
[SixRows]::Multiply($n,$a,$b,$c)
$c[0] # 42
```

## The test against Intel

All methods multiply a dense n × n matrix by an n × 8 panel using one thread and Float64. Each case consists of a size, a seed and one of two input patterns. Fixed cases repeat the same inputs. Rotating cases cycle through distinct matrices covering at least 24 MiB, with distinct inputs and outputs. Rotation starts at 256 rows. Ordinary DGEMM and Intel's shape-specific JIT both use oneMKL 2026.3, sequential LP64. Each JIT request succeeded. All methods are warmed up. Code generation, compilation, Intel kernel creation, input allocation and validation are outside the timed loops.

The main trial used six fresh seeds. Each win compares median times in a single case. Ratios are the median of those within-case comparisons. All competitors ran together in the same experiment.

| Baseline | Tuned8 wins, fixed | Tuned8 wins, rotating | All wins | Baseline time / Tuned8 time |
|---|---:|---:|---:|---:|
| Direct8 | 48/48 | 36/36 | 84/84 | 1.196× |
| Intel DGEMM | 45/48 | 36/36 | 81/84 | 1.274× |
| Intel JIT | 12/48 | 17/36 | 29/84 | 0.964× |
| Same six-row schedule for all sizes | 29/48 | 19/36 | 48/84 | 1.006× |

**Intel JIT’s median speedup fell from 1.257× over Direct8 to 1.038× over Tuned8.** It won 55 of 84 cases against Tuned8. Nine cases favoured Tuned8 by more than 5% of Intel's time, and 34 favoured Intel by more than 5% of Tuned8's time. Small timing differences on a laptop can change sign across runs. The [earlier oneMKL study](MKL.md) separately measures Intel's setup cost.

## What the generator learned

[generate8.py](generate8.py) emits C# intrinsics with matrix offsets fixed in the source. R is the output rows per group. U is the number of consecutive contraction terms written out per inner iteration. A marks a 64-byte-aligned stack copy of the panel, whose copy time is included. The accumulator order is unchanged. The eight sizes below have specialised methods. Other sizes fall back to Direct8.

| n | Frozen schedule | Tuned8 wins over Intel JIT | Median Intel time / Tuned8 time |
|---:|---|---:|---:|
| 64 | R6U8 | 0/6 | 0.895× |
| 128 | R6U2 | 0/6 | 0.918× |
| 256 | R6U4 | 3/12 | 0.957× |
| 504 | R6U4 | 5/12 | 0.968× |
| 512 | R6U4A | 7/12 | 1.002× |
| 1000 | R6U8 | 3/12 | 0.978× |
| 1024 | R6U4 | 5/12 | 0.983× |
| 1536 | R5U4 | 6/12 | 0.990× |

The [training pass](tuning8.json) tested 12 candidates per size on four seeds. [select8.py](select8.py) divides each candidate's median by the median across candidates for the same seed and size. The smallest median normalised time over the four seeds determines the [frozen choices](plans8.json). The six validation seeds were kept separate.

The uniform control uses R6U4 at every size, still compiling offsets for that size. At 256, 504 and 1024 both dispatchers call exactly the same generated method. The timing differences there show how much measurement noise and dispatch can matter. In the 48 cases where the schedules actually differ, tuning won 26 times with a 1.004× median speedup. This gives little evidence for a reliable advantage from per-size selection.

## Can one compact loop do the job?

A [separate trial](stride-samples.json) replaced ordinary DGEMM with SixRows, which computes offsets from the runtime stride. It used four more seeds. Both six-row implementations process four terms per inner iteration in this comparison of SixRows with the uniform control. Their addressing code also differs, so the comparison cannot isolate the cost of runtime offsets.

| Baseline | SixRows wins | Median baseline time / SixRows time |
|---|---:|---:|
| Direct8 | 56/56 | 1.203× |
| Intel JIT | 16/56 | 0.944× |
| Uniform generated R6U4 | 21/56 | 0.971× |
| Tuned8 | 27/56 | 0.989× |

## Reproduce

The [checker](tuned-check.cjs) reconstructs all eight choices from 4,608 training timings. It verifies 14,000 held-out timings from the [main archive](tuned-samples.json) and the stride trial, including coverage, median values, disjoint seeds, thread count, Intel JIT status and reported errors. Each held-out case rotates five methods through 20 rounds, with every method in each slot twice per direction.

The harness checks exact small-integer products against scalar multiplication at all eight target sizes and four extra sizes. All new loops must match Direct8 bitwise for random finite inputs. The [standalone test](test-tuned.ps1) compares both public functions with scalar fused multiply-add across 21 sizes. It passed 92,912 bit comparisons and 210 invalid calls, then passed again with hardware intrinsics disabled.

The recorded machine ran Windows, PowerShell 7.7.0 and .NET 11.0.0. Check the archives with Node.js. To build Tuned8 for use, run the generator without flags and compile its output together with Direct8.cs. Its public call is Tuned8.Multiply(n, matrix, panel, output). Use the supplied plans to reproduce the comparison. Repeating training can select different schedules, so the commands below print the new choices without changing the frozen file.

```powershell
node tuned-check.cjs
python generate8.py | Set-Content Tuned8.cs -Encoding utf8NoBOM
pwsh -NoProfile -File ./test-tuned.ps1
pwsh -NoProfile -File ./run-tuned.ps1 -Train -OutFile local-train.json
python -B select8.py local-train.json
python fetch-mkl.py
pwsh -NoProfile -File ./run-tuned.ps1 -StartSeed 11351 -OutFile local-a.json
pwsh -NoProfile -File ./run-tuned.ps1 -StartSeed 36926 -OutFile local-b.json
pwsh -NoProfile -File ./run-tuned.ps1 -StartSeed 63773 -OutFile local-c.json
pwsh -NoProfile -File ./run-tuned.ps1 -Stride -StartSeed 32715 -OutFile local-d.json
pwsh -NoProfile -File ./run-tuned.ps1 -Stride -StartSeed 57420 -OutFile local-e.json
node tuned-check.cjs local-a.json local-b.json local-c.json local-d.json local-e.json
```

The benchmark needs the same Windows AVX2 setup as the Intel study. Treat the results as measurements of these implementations on this CPU. They do not establish a general matrix multiplication speedup or a GPU result.
