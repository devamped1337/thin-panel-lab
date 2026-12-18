# Stage 5 plan · Four layouts

Test a finite specialization inspired by the two-column example and the many-layout cross terms in [Uznański's paper](https://github.com/izulin/thinmatmul/blob/main/main.tex). The previous literal, paired and seven-product code is described in [METHOD.md](METHOD.md). The new schedule is a separate experiment. No priority or rank-record claim.

Let s = abc, n = 2s. Split the matrix into four s by s blocks. Index the entries of each with three pairs of digits, of radices a, b and c. Choose one digit from each pair for the column, the other for the row. Use the four even-parity choices 000, 011, 101 and 110, one per block. Different choices share exactly one column digit.

For each common six-digit index write X_h for a block entry, x_h and y_h for its two vector entries, d_h = x_h − y_h and z = sum y_h. Form P_h = X_h (z + d_h) for the four layouts and D = sum P_h − (sum X_h) z. Each target h sums P_h and D over its column digits. Remove X_h y_k from the first sum and X_k d_k from the second for each k different from h. Each unwanted vector entry depends on just one free digit. Sum the matrix entries over the other two first. The corrected results give X_h x_h and X_h d_h after summation. Subtract to recover the second column. The predicted count for two vectors is 5s² + 8s(a+b+c) products, preserving left and right order.

Check the identity by exact coefficient expansion, integer tests, noncommuting entries and instrumented operation counts. Compare two-column product counts against direct and the Hopcroft–Kerr count cited in Section 2. Count additions too. Test the practical effect of the extra sums in two regimes.

- Time FP64 on two columns against conventional code and a wider version sharing layout work across four column pairs against the prior eight-column kernel. Check against ordinary fused evaluation. Include a numerical cancellation diagnostic.
- Time exact integer products against direct and the repository's earlier pair formula at several operand lengths. Keep raw timings, separate repeated use of a prepared matrix from rebuilding its forms, and compare like with like in the same runtime.
- Keep losses, control for timing order, and distinguish product counts, total work and elapsed time. Do not infer general speedups from one CPU, large integers or cached inputs.
