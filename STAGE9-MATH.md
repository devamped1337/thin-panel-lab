# Stage 9 · Two columns with repeated vertex labels

[Implementation](multiset_groups.py) · [Checks](stage9-check.py) · [Results](STAGE9.md) · [Stage 8 baseline](STAGE8-AUDIT.md)

This is an upper bound from an explicit arithmetic circuit over a ring. All products have the matrix factor on the left. Repetition in a label or sum means repeated addition, including in small characteristic. The comparison counts bilinear products only. The leading term remains $7n^2/6$. No optimality or priority claim is made.

## A single rule for every matrix entry

Use the first $n$ labels in order $00,01,11,02,12,22,\ldots$ (increasing larger endpoint, then smaller endpoint). For $A=ab$, write $e_A$ for its coordinate vector. Set $e_A=0$ for missing labels. Let $H_A(c)=e_{ac}+e_{bc}$. For each multiset $T$ of four vertices arising as $A+B$, form the vector $v_T$ by summing the coordinate vectors of its six **positional** pairs. For example, $v_{aabb}=e_{aa}+4e_{ab}+e_{bb}$ for distinct vertices. The list of **matrix entries** for that group contains each ordered decomposition once, so the example has at most three entries, including just one $(ab,ab)$.

Writing $B=cd$ gives the key identity

$$
v_T=e_A+e_B+H_A(c)+H_A(d).
$$

This partitions the six positions into two internal pairs and four cross pairs. It holds with repeated vertices and after projection to the retained labels. In particular, a retained pair contributes to the vector even when its complement is missing.

Put $d'=x-y$. For each group use $z=v_T^\top y$ and form

$$
p_{AB}=M_{AB}(z+d'_B),\qquad
\Delta_T=\sum p_{AB}-\left(\sum M_{AB}\right)z.
$$

Accumulate $p_{AB}$ in $F_A$ and distribute $\Delta_T$ to $S$ with multiplicities $v_T$. This uses one product per ordered entry plus one per group. For a single entry the excess over $M_{AB}x_B$ at $F_A$ is $M_{AB}(v_T-e_B)^\top y$. Its excess over the desired contribution to $S$ is $(v_T-e_A)M_{AB}d'_B$. Here coordinate vectors indicate addition into output slots.

## Division-free correction

Choose vertex 0 as the anchor and use $m$ vectors for each retained $A$,

$$
W_{A,0}=e_A+2H_A(0),\qquad W_{A,u}=H_A(u)-H_A(0)\quad (u>0).
$$

Let $\lambda_0(B)=1$ and for $u>0$ let $\lambda_u(B)$ count occurrences of $u$ in $B$. Then $\sum_u\lambda_u(B)W_{A,u}=v_T-e_B$. Indeed each nonzero endpoint replaces one of the two anchor terms. Interchanging $A,B$ gives the other excess. Therefore for each $A,u$ subtract

$$
\left(\sum_B \lambda_u(B)M_{AB}\right)(W_{A,u}^\top y)
\quad\text{from }F_A,\qquad
W_{A,u}\left[\left(\sum_B \lambda_u(B)M_{BA}\right)d'_A\right]
\quad\text{from }S.
$$

The bracketed product is formed once before distributing. This costs $2mn$ products and cancels both errors, including the diagonal. Return $(F,F-S)=(Mx,My)$. No inverse of 2 or commutation is required. Every input entry participates in a bounded number of sums, so additions also cost $O(n^2)$.

## Exact count at arbitrary side

Choose $k$ maximal with $\binom{k+1}2\le n$ and write $b=n-\binom{k+1}2$. Thus $m=k+[b>0]$. In addition to the complete layer there are $b$ ordinary pairs touching a new vertex, without its loop. With zero occurrences of the new vertex, all four-multisets on the old vertices occur. With one occurrence, the old triple must touch the $b$ neighbours. With two occurrences both other vertices must be neighbours, possibly equal. More occurrences are impossible. This gives

$$
G=\binom{k+3}4+\binom{k+2}3-\binom{k-b+2}3+\binom{b+1}2,\qquad
P_9=n^2+G+2mn.
$$

For a full layer, $6(4P_9-5n^2)=n(-m^2+55m+12)$, so the first complete win occurs at $m=56$, side 1596. The incomplete layer reaches the target four sides earlier.

### Strict crossings and tail proof

The exhaustive integer check through side 4096 gives $4P_9<5n^2$ exactly on

$$
[1592,1596]\cup[1642,1657]\cup[1693,1723]\cup[1742,\infty)
$$

within the checked range. For $k\ge67$ bound $G$ and $2mn$ by the next full layer and $n^2$ below by the previous full layer. Then

$$
4P_9-5n^2\le4\binom{k+4}4+8(k+1)\binom{k+2}2-\binom{k+1}2^2
=\frac{k+1}{12}(-k^3+63k^2+196k+144)<0.
$$

Indeed $k^2(k-63)\ge4k^2>196k+144$ there. The tail starts at side 2278, overlapping the finite check.

### Same-size comparison with the implemented Stage 8 edge schedule

Substitution into the [edge formula](STAGE8-MATH.md) for $n\ge6$ gives

$$
P_8-P_9=
\begin{cases}
k(k+1)(k-4)/6 & b=0,\\
\binom{k+2}3-2(k+1-b)k-\binom{b+1}2-2e & b>0,
\end{cases}
$$

where $e=k$ for $b=1$, $e=1$ for $b=2$ and otherwise $e=0$. In the second line the gap is smallest at $b=1$ since an increment adds at least $2k-(b+1)$ and $e$ cannot increase. This minimum is $k(k+1)(k-10)/6-1$, positive for $k\ge11$. The finite check covers the smaller cases. Side 56 is the last failure of strict dominance. Every side from 57 onward saves products over Stage 8. This is a lower-order improvement of order $n^{3/2}$, so its percentage shrinks with size.

## Control experiment · arbitrary simple graphs

Could we obtain the same early crossing just by picking a clever **ordinary** edge family? For the Stage 8 rule the answer is no through side 2006. This includes any simple graph, even with a different vertex count. The bound assumes Stage 8's three diagonal products per edge, one group per adjacent pair, one group per used four-set with all present edges active, and two products per nonempty external margin. It does not bound other correction schemes.

Fix one edge. Let $s$ count adjacent edges, $D=n-1-s$ disjoint partners and $\ell$ nonempty external margins for this edge. Charge half an adjacent group to each endpoint label. For a disjoint partner, let $p$ be the number of opposite pairs present on their four vertices. Charge $1/(2p)$ to the fixed edge for that partner. Summing these charges recovers each group exactly once.

* Every partner costs at least $1/6$. If $p<3$ it costs at least $1/12$ more. A three-pair group requires both vertices of the partner to be common neighbours of the fixed edge's endpoints. There are at most $c=\lfloor s/2\rfloor$ common neighbours, so at most $\binom c2$ such partners.
* If $p=1$ there is a further $1/4$ charge. A second opposite pair requires each endpoint of the disjoint partner to touch a mixed edge. Each such endpoint gives a nonempty margin, witnessed by this partner. Hence at most $\binom\ell2$ partners have $p\ge2$.

Including corrections, the per-edge overhead above the primary $n^2$ is bounded below by

$$
2+\frac s2+2\ell+\frac D6+
\frac{[D-\binom c2]_+}{12}+\frac{[D-\binom\ell2]_+}{4}.
$$

Here $[x]_+=\max(0,x)$. For each $s=0,\ldots,n-1$ minimize over integer $\ell\ge0$. It suffices to check zero, the largest $t$ with $\binom t2\le D$, and $t+1$. The expression is concave on the first interval and increasing after it. The checker uses exact integers scaled by 12. The minimum is at least $n/4$ for every $n\le2006$, which excludes a strict win. At 2007 this relaxation falls short by $1/12$ per edge.

### Closing the seven remaining sides

Suppose $2007\le n\le2013$ and some graph wins. Set $h=2016-n$. Some edge has overhead strictly below $n/4$. For that edge put

$$
\delta=3n-24-6s-2D-24\ell .
$$

The number of disjoint partners with $p<3$ is strictly less than $\delta$ by the charges above. The short integer loop in `close_edge_gap` tests $0\le s<n$ and every $\ell\ge0$ with positive $\delta$. It retains only possibilities with

$$
[D-\tbinom{\lfloor s/2\rfloor}2]_++3[D-\tbinom{\ell}2]_+<\delta.
$$

Every survivor has $s=124$ or $125$, $\ell=62$, and $D-\binom{61}2\ge\delta$. Thus there are exactly 62 common neighbours. Take those vertices and the two endpoints as a 64-vertex core. At most $s-124$ adjacent edges leave it. A disjoint partner extending outside cannot have $p=3$. Consequently the number $q$ of edges not internal to the core satisfies $q\le s-124+\delta-1\le9-h$. The core is missing $r=h+q\le9$ edges from a complete graph.

Let $B=2(2016)+3\binom{64}3+\binom{64}4+2(2016)(62)$ be the complete core overhead. Bound the change term by term.

* The linear term loses $2h$. The adjacent count loses at most $124r$. Removing $r$ labels costs at most $62r$ internal margins. For a surviving label and another core vertex, a disjoint partner at that vertex always exists because internal degrees are at least 54. A missing margin therefore needs two missing edges with that common vertex. Their unordered pair determines the margin. This loses at most $\binom r2$ additional margins, each worth two products.
* A lost internal four-set needs a missing edge in each of its three perfect matchings. Pick one from each. They pairwise intersect, hence form a star determining the four-set, or a triangle with at most 61 choices of fourth vertex. At most $\binom r3$ stars and $\lfloor\binom r2/3\rfloor$ triangles occur since two edges determine at most one triangle.
* For each exterior edge, fix one endpoint outside the core. Of the $n-q$ internal partners at most 63 touch the other endpoint. A second pairing requires the fixed outside endpoint to have another edge to a vertex of the internal partner. At most $q-1$ such edges exist, excluding at most $63(q-1)$ partners. Each remaining pair gives its own one-pair group, counted exactly once here and separate from all internal groups.

Therefore the overhead is at least

$$
B-2h-248r-2\binom r2-\binom r3
-61\left\lfloor\binom r2/3\right\rfloor+q(n-q-63q).
$$

Over the 28 allowed $(h,q)$ choices this lower bound exceeds $n^2/4$ by at least $2095/4$, a contradiction. Stage 8 attains a strict win at 2014. **The first crossing at 2014 is optimal for this simple-graph schedule.** No claim is made about the best permanent threshold over graphs. The repeated-label construction changes the schedule. This argument includes finite computations and has not been formally verified.
