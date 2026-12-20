# Stage 2 test plan

Use all 200 dimensions, both layouts and the separate 36-size rotation subset from [Stage 1](STAGE1-PLAN.md). Each dimension is already known. The four new panel widths are the test. Keep row-major FP64, one thread, the prepared Intel oneMKL JIT, the two-pass layout crossover and scalar fused reference. Use a new input seed per size, width and reuse policy. Both layouts receive the same logical data.

Freeze a four-step unroll and twelve full-tile vector sums per width before timing. Use 12 rows by 4 columns, 4 by 12, 3 by 16, and two adjacent 3 by 16 tiles for 32. No picking the fastest variant per size. Stage 2 tests these implementations, not every possible kernel.

Use six ABBA and six BAAB blocks plus four identical-code controls per case. Calibrate batches toward at least 0.8 ms per slot, capped at 8192 repetitions. Keep all measured samples. Use the Stage 1 median block ratio and geometric mean across layouts. A ratio above one favors our kernel. Count each width separately. A width passes if more than half of the 200 primary sizes favor our kernel and both layout medians exceed one. Report any JIT fallback separately, with ordinary DGEMM as a secondary comparison in those cases only. Do not count fallbacks toward JIT wins. Keep the rotation scores separate.

Report layout, timing order and identical-code controls, complete per-size results, correctness and limitations. Do not substitute a subsequent tuning run for this test.
