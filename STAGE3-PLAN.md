# Stage 3 plan

Can one local tuning run improve on the existing fixed kernels on dimensions excluded from tuning? Freeze [the split](stage3-grid.json) before running. Use 4, 8, 12, 16 and 32 FP64 columns. Use three size bands, 64–255, 256–767 and 768–1535. Each gets six training dimensions and eight held-out dimensions. Test every shape with A/B/C base offsets 0/0/0 and 8/24/56 bytes modulo 64. Reuse one input set within each case.

For each width compare the previous fixed kernel against five alternatives. Change the unroll to two or eight, reduce the number of rows, or split the inner dimension into short or long blocks. Use the same set of alternatives across processors. Only the measurements on the host determine the local choices. Require AVX2 and FMA on Windows x64.

Train using 12 rounds, each method visiting every timing position twice. Score each challenger by the median of the 12 baseline/challenger ratios within a layout, then the geometric mean across the two layouts. To qualify, a challenger must win at least four of six training dimensions and reach a median ratio of at least 1.02. Use the qualifying choice with the highest median, breaking ties by list order. Otherwise retain the prior kernel. Choose once per width and band. Use the fixed design outside the trained range.

Freeze the resulting profile before the held-out test. Compare the selected kernel against the prior fixed kernel and Intel's prepared oneMKL JIT on identical pointers. Balance timing positions and use mirrored order. Report the median block ratio, combine layouts by geometric mean and weight dimensions equally. Count unchanged choices as exactly one versus the prior kernel and report the measured discrepancy as a control. Report scores on changed shapes separately, along with the entire grid. Never count an Intel fallback as a JIT win. No changes to the profile based on test timings.

Validate all generated outputs against scalar fused arithmetic before timing. Check buffer integrity. Preserve raw timings, decisions and results. Separate the ability to tune on another CPU from measured evidence on a physical processor.
