# Stage 8 · Grouping disjoint subsets by their union

This is a construction for two columns. It leaves the four masks in [Stage 7](STAGE7-BOUND.md) behind, so the restricted lower bound there does not apply. No claim of novelty, minimum rank or independent formal verification is made. [edge_groups.py](edge_groups.py) implements pairs of labels at arbitrary side lengths. [subset_groups.py](subset_groups.py) implements the general complete case.

## The group identity

Take an $n$ by $n$ matrix $M$ and vectors $x,y$ over a ring, and put $d=x-y$. We accumulate $F=Mx$ and $S=Md$, returning $F$ and $F-S$. Matrix factors stay on the left throughout.

Consider a group with a set of active indices $U$ and a list of off-diagonal directed entries $(i,j)$ with both endpoints in $U$. Let

$$
z=\sum_{u\in U}y_u,\qquad
P_{ij}=M_{ij}(z+d_j),\qquad
\Delta=\sum_{(i,j)}P_{ij}-\left(\sum_{(i,j)}M_{ij}\right)z.
$$

Add each $P_{ij}$ to $F_i$ and the same $\Delta$ to every $S_u$ for $u\in U$. One extra product for the entire group gives $\Delta=\sum M_{ij}d_j$. The two channels share all of the $P_{ij}$ products. For one entry $(i,j)$ we have the desired $M_{ij}x_j$ in $F_i$ and $M_{ij}d_j$ in $S_i$. The unwanted terms are

* $M_{ij}y_u$ in $F_i$ for each $u\in U$ except $j$.
* $M_{ij}d_j$ in $S_u$ for each $u\in U$ except $i$.

The point of the grouping below is to collect these sums cheaply.

## Complete layers

Use all $t$-element subsets of $m$ symbols as both row and column labels, with $m\ge 2t$, $t\ge1$ and $n=\binom mt$.

1. For each set $T$ of size $2t$, the active labels are all $t$-subsets of $T$. Group all directed entries $(A,T\setminus A)$. Each disjoint ordered pair occurs exactly once, in the group of its union. There are $q=\binom{2t}t$ entries per group.
2. For two distinct overlapping labels $A,B$, group just $(A,B)$ and $(B,A)$ with active set $\{A,B\}$. The first product simplifies to $M_{AB}(x_B+y_A)$, with the corresponding formula for the other direction.
3. Handle diagonal entries and all unwanted terms at the original row or column with three products per label. Before looping over the groups initialize

$$
F_A=M_{AA}x_A-\left(\sum_{B\ne A}M_{AB}\right)y_A,\qquad
S_A=\left(M_{AA}-\sum_{B\ne A}M_{BA}\right)d_A.
$$

The overlapping groups now require no further corrections. For a disjoint pair $A,B$, the other active labels are all mixed sets $J\cup W$ with nonempty proper $W\subset B$ and $J\subset A$ of size $t-|W|$. Fix $A$ and an external $W$ of size $1$ through $t-1$. Define

$$
L_{A,W}=\sum_{B\cap A=\varnothing,\ W\subset B}M_{AB},\qquad
R_{A,W}=\sum_{B\cap A=\varnothing,\ W\subset B}M_{BA}.
$$

Subtract $L_{A,W}\left(\sum_J y_{J\cup W}\right)$ once from $F_A$. Compute $R_{A,W}d_A$ once and subtract the result from every $S_{J\cup W}$. Each unwanted mixed term occurs exactly once, since its external set relative to $A$ is unique. The two coefficients generally involve different matrix entries. Only the main group products are shared across channels. Within the corrections one channel shares a coefficient across inputs and the other shares a product across outputs.

## Count

Let $D=n\binom{m-t}t$ count directed disjoint entries. All off-diagonal entries together require $n(n-1)$ primary products. Add one product per group, the three diagonal products per label, and both mixed corrections. The result is

$$
P_t=n^2+2n+\binom m{2t}
+\frac{n(n-1)-D}{2}
+2n\sum_{k=1}^{t-1}\binom{m-t}k .
$$

For fixed $t$ the intersecting pairs and mixed corrections cost $O_t(nm^{t-1})$ products, and $\binom m{2t}=D/q$. Thus

$$
P_t=\left(1+\frac{1}{\binom{2t}t}\right)n^2+O_t(n^{2-1/t}).
$$

For any fixed $t$, an arbitrary side can be padded to the next complete layer. The gap between layers is $\binom{m-1}{t-1}$, so padding is absorbed by the same error term. Arithmetic including additions stays $O_t(n^2)$ since each entry contributes to only a bounded number of sums for fixed $t$. This does not give a uniform practical speed estimate as $t$ grows.

| Label size | Directed entries in a disjoint group | Leading product coefficient |
|---:|---:|---:|
| 1 | 2 | 3/2 |
| 2 | 6 | 7/6 |
| 3 | 20 | 21/20 |
| 4 | 70 | 71/70 |

A lower leading coefficient can come with a larger finite cost. The main performance experiment uses $t=2$ only.

## Edge labels without padding

For $t=2$ call a label an edge. On four distinct vertices a full group contains the six ordered pairings of opposite edges. For example, the entry from edge 12 to edge 34 contributes unwanted terms at edges 13, 23, 14 and 24 in addition to the row and column terms handled above. For external vertex 3, edges 13 and 23 use the same coefficient. Likewise for vertex 4. The complete count simplifies to $7\binom m4+15\binom m3+3n$.

For $n\ge6$ take the smallest $m$ with $\binom m2\ge n$. Keep all edges on the first $m-1$ vertices, then just enough edges at the last vertex to reach $n$. Put $r=\binom m2-n$ and $b=m-1-r$. In each four-set, keep all present edges active and include only directed pairings where both opposite edges exist. Skip the group when it has no such pair. An edge lacking its opposite must still participate in $z$ and receive $\Delta$ if the group is used. The same argument works because every correction sum is restricted to present edges.

* There are $G=\binom m4-\binom r3$ used four-sets. A group disappears precisely when its last vertex has no neighbour in its other three vertices.
* There are $A=3\binom m3-2r(m-2)+\binom r2$ adjacent unordered pairs. Each absent edge removes $2(m-2)$ pairs, and two absent edges themselves form a pair counted twice.
* Start with $n(m-2)$ edge/external-vertex choices. Subtract $\binom r2$ when neither mixed edge exists. Also omit choices without any disjoint partner containing the external vertex. Only the last vertex can require this additional adjustment. If $b=1$ subtract $m-2$ for edges touching its only neighbour. If $b=2$ subtract one for the edge between its two neighbours. Call the remaining number $L$.

The exact schedule count is $n^2+2n+G+A+2L$. Below side 6 the Python implementation uses direct multiplication. The FP64 experiment covers sides 6 through 2048. See [the tests](stage8-proof.py) for checks on incomplete groups, counted products, ordered monomials and noncommuting entries.
