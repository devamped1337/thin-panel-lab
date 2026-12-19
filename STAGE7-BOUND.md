# A tight count for merging correction addresses

This note concerns one restricted class of implementations of the [four-layout identity](STAGE5.md). It gives an explicit schedule and a matching lower bound **within that class**. It makes no assertion about the minimum tensor rank of matrix multiplication, the best known algorithm, or priority.

## Setting and result

Let $m,c$ be positive integers, $s=m^2c$ and $n=2s$. Label a square matrix by four $s$ by $s$ blocks, with block number $h=2H+B$ for block row $H$ and block column $B$. Each row or column within a block has three digits of radices $(m,m,c)$. Use the Stage 5 masks 000, 011, 101, 110 in that order.

We allow arbitrary, independent permutations of the $s$ local rows and $s$ local columns of each block. The five products per common index and the two correction channels stay fixed. Within a channel we may collect coefficients of terms having the same **physical output row and physical input column** before multiplying. We count one product per occupied address per channel, without factoring across addresses, changing the channels, or using any special values of the data. The coefficients are sums of matrix entries. Over a free integer input they are nonzero at every occupied address.

**Claim.** The minimum number of correction products in this class for two columns is

$$
8\big[s(m+c)-mc\big].
$$

Adding the main terms gives $5s^2+8[s(m+c)-mc]$ bilinear products. All operations preserve the order of the two factors and the schedule works over noncommutative rings. The bound concerns the address-counting model above, including when a particular ring allows other simplifications.

## Construction

Within block $h$, interchange the first two row digits if $B=1$, and the first two column digits if $H=1$. Leave the last digit alone. The swaps are bijections since the first radices agree. The matrix, vector lookups and output destinations must all use the physical coordinates.

Recall the two sums from Stage 5. In virtual coordinates set $z=\sum_k y_k$ and $P_h=X_h(z+x_h-y_h)$. The shared quantity is $\sum_h P_h-(\sum_h X_h)z=\sum_h X_h(x_h-y_h)$. When accumulated into layout $h$, each other layout $k$ contributes the unwanted terms $X_h y_k$ and $X_k(x_k-y_k)$. Both corrections have the same physical address. Before any permutations, the input column for fixed local output row $r$ of $h$ is $r$ with just digit $(h\mathbin{\mathrm{xor}} k)-1$ replaced by an arbitrary digit, in the column half of $k$. This follows because the two masks agree at just that position.

Fix an output half $H$, input half $D$ and physical local output row $r=(r_0,r_1,z_0)$. Put $p=r_D$, $q=r_{1-D}$. Write a physical local input column as $t=(t_0,t_1,t_2)$. Here are all possible ordered layout pairs for these two halves.

| Source $h$ | Other layout $k$ | Free virtual digit | Physical column set |
|---|---|---:|---|
| $(H,1-D)$ | $(H,D)$ | 0 | $t_H=v,\ t_{1-H}=p,\ t_2=z_0$ |
| $(H,D)$ | $(1-H,D)$ | 1 | $t_H=v,\ t_{1-H}=p,\ t_2=z_0$ |
| $(H,1-D)$ | $(1-H,D)$ | 2 | $t_H=p,\ t_{1-H}=q,\ t_2=w$ |

The first two sets are identical for all $m$ choices of $v$. The third has $c$ choices of $w$. It meets the first set in one point precisely when $r_0=r_1$. There are $mc$ such rows per half. This gives $s(m+c)-mc$ occupied addresses for each pair of halves, four pairs of halves, and two channels. The five main products per index remain intact.

In [aligned_four.py](aligned_four.py), `corrections` obtains the construction by reindexing the old buckets. `merged` evaluates the table directly using row and column partial sums. For each coincident pair the identity $Lu+L'u=(L+L')u$ moves one addition into setup and removes one product. That is why total additions for one setup and one application stay unchanged.

## Why arbitrary block-local permutations cannot do better here

Fix $H,D$ again and consider the same three ordered pairs. Work in the virtual row coordinates of the first source $(H,1-D)$ and the virtual column coordinates of the last target $(1-H,D)$. This merely renames physical addresses. Fix the last two source digits $y,z$ and vary the first digit $x$ over $m$ values. In the resulting group of $m$ rows the three families of column sets are as follows.

* The first is one common $m$-element set $A$, independent of $x$. Its other target can have an arbitrary column permutation.
* The middle one is a line $B_x$ of the form $\{(u_x,j,v_x):0\le j<m\}$. The other source can use an arbitrary row permutation. Even allowing a separate choice of line for every $x$ suffices for this lower bound.
* The last is $C_x=\{(x,y,w):0\le w<c\}$. These $c$-element sets are pairwise disjoint.

Middle lines are identical or disjoint. Each meets the union of the last sets in exactly one point, and that point belongs to the set indexed by the line's first digit. Put $d=|A\cap\bigcup_x C_x|$. Counting $A$ and $C_x$ alone over all rows gives $m(m+c)-d$ addresses. We need at least $d-1$ additional addresses from the middle lines.

If $d\le 1$ we are done. Otherwise $A$ is not itself a middle line. For a row to contribute no additional address, $B_x$ must contain exactly $m-1$ points of $A$, and its remaining point must belong to $C_x$. When $m\ge3$, two distinct lines cannot each contain $m-1$ points of $A$, since $2(m-1)>m$. A single line can have its remaining point in at most one $C_x$. Thus at least $m-1\ge d-1$ rows each add at least one address.

For $m=2$ and $d>1$, both points of $A$ are in the union of the last sets. A line meeting $A$ then uses up its only intersection with that union, so it cannot also supply a new point from $C_x$ outside $A$. Every row contributes at least one new address. The $m=1$ case already has $d\le1$.

The group therefore needs at least $m(m+c)-1$ addresses. There are $mc$ disjoint row groups for each choice of $H,D$, which proves the claimed bound after multiplying by four and then two. The construction attains it.

## Checks and limits

[stage7-proof.py](stage7-proof.py) expands ordered coefficients for seven small shapes, instruments product and sum counts, compares the two constructions bucket by bucket, and tests reuse on noncommuting inputs. For nine small $(m,c)$ pairs it also enumerates every possible $A$ in the relaxed local problem above and minimizes over $B_x$ independently. These are executable checks alongside a pencil-and-paper argument. No proof assistant or independent referee has verified the general argument.

A different mask family, a basis change, combining products across different addresses or channels, or modifying the five main products all fall outside this result. The savings affect the finite correction term. For $m=c$ the leading coefficient remains $5/4$ in units of $n^2$.
