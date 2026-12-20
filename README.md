# Thin panel lab

**[Stage 23 · Final comparison](STAGE23.md)** · [Selector](select23.py) · [Native code](exact23.c) · [Tests](stage23-test.py) · [Benchmark](stage23-bench.py)

Keep Stage 22 for short dense batches. Seven-way beat it in 8/32 three-call batches and eight-way in 0/32. With twelve calls on each of four fresh 320 × 320 matrices at 4096 bits, both deeper splits won all four, including setup. Eight-way had a median paired speedup of 1.091× there. These are opt-in experiments on one host. Defaults are unchanged.

**[Stage 22 · Smaller six-way matrix cache](STAGE22.md)** · [Selector](select22.py) · [Kernel](exact22.c) · [Tests](stage22-test.py) · [Benchmark](stage22-bench.py)

The opt-in packed cache reduced matrix storage by 26.5–27.0% across four dense shapes. It beat Stage 21 in 31 of 32 three-call batches and 53 of 64 repeat comparisons. Separate process samples include peak working sets at sides 256 and 512.

**[Stage 21 · Six-way Toom on random dense panels](STAGE21.md)** · [Selector](select21.py) · [Kernel](exact21.c) · [Tests](stage21-test.py) · [Benchmark](stage21-bench.py)

The opt-in path won 26 of 32 three-call batches and all 64 repeat calls against Stage 20. Its larger matrix cache costs time to prepare. Single-use plans retain Stage 20.

**[Stage 20 · Value-aware dispatch](STAGE20.md)** · [Selector](select20.py) · [Tests](stage20-test.py) · [Benchmark](stage20-bench.py)

The opt-in plan removes shared offsets and powers of two from dense vector pairs when the residuals fit the compact route. It won 16 of 16 structured batches against Stage 19. Random input was effectively tied and the wide stress control lost on the paired median.

**[Stage 19 · Dense 22-bit Toom](STAGE19.md)** · [Selector](select19.py) · [Native code](exact19.c) · [Tests](stage19-test.py)

On three dense random shapes the opt-in path beat the Stage 18 default in 21 of 24 batches and Stage 18 Toom in 15. At side 320 the two Toom implementations split the wins. The report includes a separate aligned-digit stress test and both sets of raw timings.

**[Stage 18 · Intermediate widths and three-way splitting](STAGE18.md)** · [Selector](select18.py) · [Native code](exact18.c) · [Tests](stage18-test.py)

The new compact routes won 28 of 36 matched batches against Stage 17 and 33 against native FLINT on six changed shapes. Dense Toom-3 stays experimental after uneven repeat timings and a loss at side 320. Earlier selectors are unchanged.

**[Stage 17 · Mixed-width products and native FLINT](STAGE17.md)** · [Selector](select17.py) · [Native code](exact17.c) · [Benchmark](stage17-bench.py)

The opt-in split loop won all 12 mixed/mixed batches against Stage 16 and eight of 12 against four in-process FLINT row blocks. Large dense inputs keep the previous calculation after a measured regression. The report includes the losses and fresh retest.

**[Stage 16 · Wider digits and compact limb products](STAGE16.md)** · [Selector](select16.py) · [Native code](exact16.c) · [Tests](stage16-test.py)

The new opt-in path won all 12 full-width three-call batches versus both earlier selectors and 29 of 36 overall versus Stage 15. It won all eight warm 4,096-bit mixed calls against four-process FLINT. Communication costs matter, and an isolated 10-second pilot startup delay remains unexplained.

**[Stage 15 · Width-aware exact integer plans](STAGE15.md)** · [Selector](select15.py) · [Native kernel](exact15.c) · [Checks](stage15-test.py)

The opt-in adaptive plan won 16/16 mixed or intermediate three-call batches against Stage 13 and lost 4/4 full-width batches. Against four-process FLINT on warm mixed calls it won 8/8 at 1,024 bits and split 4/8 at 4,096 bits. Keep the existing path for known full-width inputs.

**[Stage 14 · Adversarial review and corrections](STAGE14.md)** · [Offline replay](stage14-replay.py) · [Bounds and exactness](stage14-check.py) · [Parallel controls](stage14-race.py)

On two full-width workloads, the warm one-split plan beat explicitly row-parallel FLINT in 16/16 trials. With the same side and maximum width but mostly 32-bit entries it lost 16/16. The frozen selector cannot distinguish those inputs. Defaults remain unchanged.

**[Stage 13 · Faster setup, FLINT and automatic selection](STAGE13.md)** · [Selector](select13.py) · [Adapter](exact13.c) · [FLINT audit](stage13-audit.py)

On the tested Windows CPython 3.12 system, direct digit conversion gave a median paired setup-time reduction of 82.4% across the holdout cases. With FLINT's operands already converted, the one-split plan won 15 of 16 paired tests. Cold startup and small inputs can erase the advantage. All new paths are opt-in.

**[Stage 12 · Compact plans and matched GMP comparisons](STAGE12.md)** · [Native code](exact12.c) · [Wrapper](exact12.py) · [Audit](stage12-audit.py)

A compact one-split plan retains one third of the previous matrix digit storage. Reused plans beat the tested GMP loop in 36/36 matched follow-up calls. A separate four-worker audit at side 256 and 4,096 bits found setup frequently reversed the result. The new paths remain opt-in.

**[Stage 11 · Exact integers via digit slices](STAGE11.md)** · [Native routines](exact11.c) · [Python plans](exact11.py) · [Reuse checks](stage11-repeat.py)

On this Windows x64 host, sequential oneMKL with balanced digits and one Karatsuba split beat a direct OpenSSL BIGNUM loop in 11 of 12 follow-up comparisons with prepared matrices. Median speedups ranged from 2.20× to 3.42× across the three cases. This separate integer path uses more memory. Existing defaults are unchanged.

**[Stage 10 · Native exact integer multiplication](STAGE10.md)** · [C kernels](exact10.c) · [Python interface](exact10.py) · [Benchmarks](stage10-bench.py)

At side 256 with 4,096-bit integers, the grouped kernel ran 1.31–1.33× as fast as a matched native direct loop when prepared and 1.22–1.23× including setup and release. Direct was faster for short integers. These are local Windows x64 results. Existing defaults are unchanged.

**[Stage 9 · Repeated vertex labels](STAGE9.md)** · [Counting argument and simple-graph limit](STAGE9-MATH.md) · [Exact implementation](multiset_groups.py) · [Checks](stage9-check.py)

The first strict win below 5n²/4 products moves from side 2,014 to 1,592. The permanent crossing moves from 2,183 to 1,742. This saves 0.86% of Stage 8 products at side 1,592. Prepared Python timings at that side were slower. The fast defaults stay unchanged.

**[Stage 8 · Six-entry groups and larger subsets](STAGE8.md)** · [Mathematical argument](STAGE8-MATH.md) · [Exact edge code](edge_groups.py) · [Larger subsets](subset_groups.py) · [Replay](stage8-check.py)

Grouping disjoint edge labels lowers the leading two-column product coefficient from 5/4 to 7/6. At side 2016 the schedule uses 5,078,640 bilinear products. Prepared FP64 lost all 32 comparisons against Stage 7. The large integer repeats beat direct but did not establish a gain over Stage 7. The fast direct defaults remain unchanged.

**[Stage 7 · Combining correction products](STAGE7.md)** · [Restricted bound](STAGE7-BOUND.md) · [Exact implementation](aligned_four.py) · [Replay](stage7-check.py)

At side 1024 a block-local digit swap cuts correction products from 98,304 to 65,024. The new count is tight for merging identical correction addresses with the same four masks. Results on one i5-8350U favour direct FP64 kernels. At 256 rows with 4096-bit Python integers, Stage 7 won 7 of 8 full timings against the older pair method, with a 2.7% median throughput gain over two seeds.

**[Stage 6 · Tiled four-layout multiplication](STAGE6.md)** · [FP64 code](Four6.cs) · [Exact arithmetic](tiled_four.py) · [Replay](stage6-check.py)

Against Stage 5 on one i5-8350U, median prepared FP64 throughput improved 2.27× for two columns and 2.24× for eight. Rebuilding and applying improved 5.45× and 5.09×. Direct kernels still won all 28 final comparisons. The four-layout path remains experimental.

**[Stage 5 · Four layouts for two columns](STAGE5.md)** · [Exact reference](four_layouts.py) · [Coefficient checks](stage5-proof.py) · [Replay benchmarks](stage5-check.py)

At side 1024 the four-layout formula saves 32.8125% of direct scalar products. Extra additions and layout traffic cost more than the savings on this laptop. Prepared FP64 lost all 28 size/width/seed comparisons against direct. With 4096-bit integers at side 256, the full calculation beat direct in six of six rounds but the older pair formula had the best median time. The direct FP32 and FP64 defaults are unchanged.

**[Stage 4 FP32 kernels and build guide](STAGE4.md)** · [Scores](stage4-scores.csv) · [Checked C# interface](FloatPanel.cs)

On one i5-8350U the 32-column FP32 kernel beat the faster of Intel SGEMM and its prepared JIT on all 24 combined size scores, with a 6.25% median throughput gain. Across five widths the median was −0.15% against Intel and 1.92× the throughput of our previous FP64 code. A separate 14-row variant improved the narrow kernels by about 2.5% over direct. Run `node stage4-check.cjs` for the main replay.

**[Stage 3 CPU tuning and local builds](STAGE3.md)** · [Held-out scores](stage3-scores.csv) · [Profile](stage3-profile.json) · [Checked C# wrapper](CpuPanel.cs)

On one i5-8350U the tuner changed 32 of 120 held-out shapes. At 32 columns it beat the previous kernel on 23/24 sizes with a median 10.25% throughput gain. The large four-column choice lost 7/8. The remaining 88 shapes kept the prior code, leaving the overall median change at zero. Build a local CPU profile with `python -B stage3.py tune` after fetching Zig. Recheck the archived results with `node stage3-check.cjs`.

**[Stage 2 on four panel widths](STAGE2.md)** · [Chart](stage2-grid.svg) · [All scores](stage2-scores.csv) · [Checked C# interface](NativePanel.cs)

On one i5-8350U the 16-column kernel won 200/200 fixed-input dimension scores against Intel’s single-threaded oneMKL JIT at a median 15.04% throughput gain. It won both layouts at 193 sizes. At 32 columns it won 195/200 at 7.91%. Four and twelve columns showed smaller gains. The report includes rotating inputs, identical-code controls, all losses and instructions to reproduce the runs.

**[Stage 1 on 200 unseen dimensions](STAGE1.md)** · [All scores](stage1-scores.csv) · [Test plan](STAGE1-PLAN.md)

On one i5-8350U the six-row U4 design beat Intel’s prepared oneMKL JIT at 179/200 new sizes, with a median 1.0276× speedup across two layouts. It won both layouts at 142 sizes. The separate rotating trial gave 32/36. All runs used one thread, FP64 and eight columns. Run `node stage1-check.cjs` to recompute the results.

**[Native AVX2 kernel vs Intel’s prepared JIT](NATIVE.md)**

For an eight-column double-precision product on one Core i5-8350U, the native U4 loop won 53/56 paired cases at a median 1.0254× speedup over the single-threaded Intel oneMKL JIT. Identical code on both sides split 28–28. [Check all 26,880 timings](native-check.cjs) with `node native-check.cjs`. The Windows build, correctness tests, earlier noisier trials and three losses are in the report.

**[Six-row kernels and held-out Intel trials](TUNED.md)**

The generated loop beat Direct8 in 84/84 cases, Intel DGEMM in 81/84 and Intel’s prepared JIT in 29/84. Intel JIT retained a median 1.038× speedup. For a compact implementation use [SixRows.cs](SixRows.cs) with [Direct8.cs](Direct8.cs). That pair beat Direct8 alone in 56/56 separate cases on the same laptop.

**[Intel oneMKL comparison](MKL.md)**

On one i5-8350U, Direct8 beat ordinary oneMKL DGEMM in 52 of 84 cases. Intel’s generated kernel beat Direct8 in 83 of 84 after setup, at a median 1.24× speedup. A separate experiment measures creation and disposal across batches of up to 128 panels.

**[Native OpenBLAS comparison](BLAS.md)**

On one i5-8350U, Direct8 beat two single-threaded OpenBLAS builds in all 144 cases where each call processed eight columns. The median speedup against the faster build was 1.85×. Combining eight panels into a single 64-column product changed the result. OpenBLAS won 22 of 32 cases even with both copies timed.

**[Standalone eight-column kernel](Direct8.cs) · [Example and benchmark results](SPLIT.md)**

The unrolled direct loop beat Direct4 in 88 of 90 cases on one i5-8350U, with a median speedup of 1.31×. With eight panels available together, a cached seven-product split tied the unrolled loop on wins. Including matrix preparation reduced its wins to 3 of 30.

Earlier experiments cover [tiling and reuse](TILES.md) and [two-row updates and accuracy](REGISTERS.md).

**Follow-up · [AVX2 layout and stride study](LAYOUT.md)** — A four-row direct kernel improved on the original in 27 of 28 cases. Packing opposite entries sped up the paired algorithm, but direct still won. The tables below preserve the original experiment.


How much is a multiplication worth? A finite-size study of multiplying a dense square matrix by a narrow panel. AI-assisted experimental code, 18 December 2026.

**Short answer.** On one Intel Core i5-8350U, paying for extra additions to save products helped with large exact integers. Direct floating-point multiplication won every original AVX2 test. These are results for the implementations here. There is no claim of a new record, a speedup over BLAS, or a result for GPU inference.

## What changed

- Fused a two-column identity using row sums, column sums and the skew part of the matrix.
- Combined it with two Strassen splits for eight columns. Then tested a Strassen–Winograd schedule and moved the fixed-matrix work into a reusable plan.
- Tested the two-column identity separately with four pairs side by side using .NET AVX2 and FMA intrinsics. The AVX test uses no recursive splits.
- Checked an extreme column-scale imbalance and a power-of-two adjustment.

See [derivation, arithmetic counts and limits](METHOD.md). The starting point was [Uznański's two-column example](https://github.com/izulin/thinmatmul/blob/e922bf6c181bb0025560e58036aafc817cf1a327/main.pdf#page=5). This repository is independent of that project.

## Main findings

At 128 × 128 times 128 × 8 the recursive hybrid needs 77,616 products versus 131,072 direct. For another panel with the same matrix, the cached plan cuts additions from 419,840 to 235,888 relative to the original hybrid. The first call still has 169,712 setup additions. Caching also holds more data.

For signed 4,096-bit entries at this size, the original hybrid took 641–663 ms versus 825–910 ms for the eight-column direct implementation, across two seeds. The cached version took 598–684 ms plus 49–52 ms for setup. It lost to the original hybrid on one seed and won on the other. Fewer additions alone did not consistently help.

For Float64, even with setup excluded, the paired AVX kernel took 1.66–5.47 times as long as direct. The extra arithmetic, transposed reads and output updates are plausible costs. These runs do not separate them. The CPU was not isolated and timings vary, so compare methods within a row.

## Reproduce

Run from this directory. No dependencies beyond Node.js (tested on v24.24.0) for JavaScript and x64 PowerShell 7 with .NET AVX2 and FMA support for the CPU test (tested on PowerShell 7.7 and .NET 11). Use a fresh shell for Add-Type. Save new measurements in a separate copy to keep the original JSON.

```powershell
node bench.cjs
node summary.cjs
# Optional full retest in a copy. The next two commands replace measured data.
node bench.cjs --full > node-results.json
pwsh -NoProfile -File ./run-avx.ps1
node summary.cjs
```

The short check runs 7,056 original basis cases plus 48 random BigInt cases, 7,168 cached-plan basis cases and 285 further exact comparisons. Each timed method is also checked before sampling. The AVX harness checks small integer-valued doubles exactly and then tests relative error on random doubles. Its unsafe intrinsics are restricted to the even dimensions checked in the program. The JavaScript routines assume input lengths, layout and shapes as in the harness. Use even n divisible by k, with k a power of two from 2 through n, for the recursive tests.

## Laptop measurements

Each row uses one square matrix of side n and eight right-hand columns. All numbers are median milliseconds per panel, except for the last AVX column. These CPU measurements are distinct from the [initial hosted V8 trials](hosted-results.json).

### Node.js

Bits = 0 means Float64, otherwise signed BigInt with the listed magnitude width. The direct methods use eight columns together (fused) or four two-column passes (direct2). Split and previous use Strassen with direct and paired leaves respectively. Win uses Strassen–Winograd with uncached paired leaves. Setup and apply time the reusable plan separately. Panel inputs are column-major. The seven methods rotate order across seven rounds, alternating direction. Each sample averages repeated calls after batch calibration. Setup and temporary allocation are included for the one-shot methods. Input generation and reference checks are excluded.

| Node n | bits | seed | fused | direct2 | split | previous | win | setup | apply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | 0 | 31415 | 3.070 | 3.051 | 3.082 | 4.060 | 5.284 | 3.657 | 4.659 |
| 128 | 0 | 57641 | 2.816 | 3.718 | 2.988 | 5.425 | 9.214 | 5.172 | 4.554 |
| 256 | 0 | 31415 | 8.106 | 13.345 | 12.325 | 16.846 | 26.232 | 12.535 | 9.752 |
| 256 | 0 | 57641 | 8.219 | 8.399 | 9.111 | 16.111 | 25.813 | 16.951 | 9.572 |
| 512 | 0 | 31415 | 38.804 | 46.607 | 53.339 | 81.325 | 88.525 | 61.932 | 46.122 |
| 512 | 0 | 57641 | 46.675 | 44.194 | 56.700 | 88.864 | 116.312 | 67.747 | 63.479 |
| 64 | 1024 | 31415 | 23.422 | 17.966 | 18.262 | 23.564 | 23.474 | 4.014 | 19.872 |
| 64 | 1024 | 57641 | 17.016 | 22.709 | 18.263 | 27.809 | 25.892 | 4.284 | 16.343 |
| 64 | 2048 | 31415 | 73.105 | 66.006 | 62.550 | 72.342 | 65.003 | 7.572 | 64.655 |
| 64 | 2048 | 57641 | 71.658 | 62.166 | 51.468 | 56.734 | 57.112 | 5.846 | 60.716 |
| 64 | 4096 | 31415 | 225.297 | 215.069 | 178.275 | 161.085 | 190.187 | 13.083 | 166.817 |
| 64 | 4096 | 57641 | 229.691 | 239.485 | 172.205 | 178.012 | 160.920 | 11.123 | 171.322 |
| 64 | 8192 | 31415 | 662.267 | 633.655 | 513.717 | 431.627 | 480.441 | 17.022 | 440.393 |
| 64 | 8192 | 57641 | 645.252 | 712.777 | 599.162 | 550.536 | 491.861 | 23.829 | 510.216 |
| 128 | 4096 | 31415 | 910.211 | 916.776 | 764.917 | 662.721 | 719.088 | 51.789 | 683.806 |
| 128 | 4096 | 57641 | 825.039 | 861.795 | 715.631 | 641.399 | 645.011 | 49.484 | 598.030 |

### AVX2

Right-hand inputs are already row-major. Both methods reuse the same preallocated output buffer. Direct uses FMA and two partial sums. Apply includes the buffer reset and uses precomputed sums and differences. Setup+apply is timed as one invocation. The ratio is cached paired time divided by direct time. Each method ran 12 rounds in rotating order.

| AVX n | seed | direct | setup | apply | setup+apply | apply/direct |
| --- | --- | --- | --- | --- | --- | --- |
| 64 | 31415 | 0.00641 | 0.02618 | 0.01545 | 0.04533 | 2.41 |
| 64 | 57641 | 0.00558 | 0.02633 | 0.01574 | 0.03955 | 2.82 |
| 128 | 31415 | 0.02440 | 0.09017 | 0.04053 | 0.12364 | 1.66 |
| 128 | 57641 | 0.01890 | 0.09775 | 0.04398 | 0.13437 | 2.33 |
| 256 | 31415 | 0.11475 | 0.42763 | 0.34289 | 0.72452 | 2.99 |
| 256 | 57641 | 0.06316 | 0.33839 | 0.17507 | 0.45074 | 2.77 |
| 512 | 31415 | 0.25293 | 1.00178 | 0.92509 | 1.84285 | 3.66 |
| 512 | 57641 | 0.31592 | 1.46501 | 1.05297 | 2.66234 | 3.33 |
| 1024 | 31415 | 1.88165 | 10.53485 | 9.99235 | 23.53545 | 5.31 |
| 1024 | 57641 | 1.58896 | 10.35520 | 8.69175 | 21.19320 | 5.47 |

## Data and checks

- [JavaScript kernels](kernels.cjs), [plans](plans.cjs), [tests and timer](bench.cjs), [raw Node samples](node-results.json).
- [AVX kernel](PanelAVX.cs), [PowerShell runner](run-avx.ps1), [raw AVX samples](avx-results.json).
- [Summary checker](summary.cjs) recomputes medians, validates counts and prints tables. Raw samples use milliseconds per call. The hosted file covers the earlier two- and eight-column V8 baseline. Its kernels use Date.now(), with eight wide rounds and twelve two-column rounds. For the hosted cases call bench(n,bits,seed,12) or wide(n,8,bits,seed,8) from kernels.cjs.
- [Strassen–Winograd scheduling](https://arxiv.org/abs/0707.2347) and [Hopcroft–Kerr](https://doi.org/10.1137/0120004) provide context for the counts.
