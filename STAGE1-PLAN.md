# Stage 1 test plan

Freeze the size list and scoring before timing. Test whether the previous single-threaded, six-row U4 design generalises beyond its eight original dimensions. Keep FP64, row-major square A, B with eight columns and C overwritten. No per-size tuning or variant selection.

[stage1-grid.cjs](stage1-grid.cjs) generates [stage1-grid.json](stage1-grid.json) deterministically. Across five bands starting at 65, 192, 384, 640 and 1024 and ending before 1536, take ten primes, ten odd composites, ten sizes congruent to 2 modulo 4 and ten multiples of 4 per band. Exclude sizes identified in prior benchmark logs. Use the first three selections per stratum of the last three bands for a separate rotating experiment.

- Primary comparison covers 200 sizes. Each gets two fixed-input cases with equal data, one with A/B/C starts aligned to 64 bytes and one at offsets 8/24/56 bytes modulo 64. Alternate which layout comes first and reverse size order for the second process.
- Secondary comparison covers 36 sizes with the same two layouts and at least 24 MiB of A entries per rotation. Keep these 72 cases separate from the primary.
- Compare prepared native U4 and Intel oneMKL JIT on the same pointers. Verify U4 against scalar fused arithmetic and Intel within 1e-11 relative Frobenius error. Log any Intel fallback separately. Do not count a fallback as a win.
- Use 12 shuffled ABBA or BAAB blocks (six per order) plus four U4 vs U4 control blocks (two per order). Score each real block as total Intel ticks divided by total U4 ticks. A case score is the median block ratio. A dimension score is the geometric mean of its two layout scores. Report the median dimension score, wins above one, ties, losses, both-layout wins and layout-specific results. Report controls separately. No timing outliers removed.
- Count the result as a broad typical advantage on this grid only if a majority of complete primary dimension scores and both layout medians exceed one. Report any incomplete coverage, sensitivity to order, subgroup losses and control variation. No claims of independent samples or portability.
