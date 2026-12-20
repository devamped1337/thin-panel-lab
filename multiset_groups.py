"""Stage 9. Two columns over any ring, with repeated labels and no division."""
from itertools import combinations_with_replacement
from math import comb, isqrt


def counts(n):
    if type(n) is not int or n < 1:
        raise ValueError("Positive integer side required")
    k = (isqrt(8*n+1)-1)//2
    b = n - comb(k+1, 2)
    m = k + bool(b)
    groups = comb(k+3, 4) + comb(k+2, 3) - comb(k-b+2, 3) + comb(b+1, 2)
    return dict(n=n, m=m, b=b, groups=groups, corrections=2*m*n,
                products=n*n+groups+2*m*n)


def prepare(matrix):
    n = len(matrix)
    m = counts(n)["m"]
    if any(len(row) != n for row in matrix):
        raise ValueError("Square matrix required")
    labels = [(a,b) for b in range(m) for a in range(b+1)][:n]
    idx = [[-1]*m for _ in range(m)]
    for i,(a,b) in enumerate(labels):
        idx[a][b] = idx[b][a] = i
    full, special = [], []
    for a,b,c,d in combinations_with_replacement(range(m),4):
        i,j,k,l,p,q = idx[a][b],idx[c][d],idx[a][c],idx[b][d],idx[a][d],idx[b][c]
        if a<b<c<d and min(i,j,k,l,p,q)>=0:
            u,v,w,t,h,g = matrix[i][j],matrix[j][i],matrix[k][l],matrix[l][k],matrix[p][q],matrix[q][p]
            full.append((i,j,k,l,p,q,u,v,w,t,h,g,u+v+w+t+h+g))
        else:
            # Count directed entries once, but positional pairs WITH multiplicity.
            pairs = dict.fromkeys((r,s) for r,s in ((i,j),(j,i),(k,l),(l,k),(p,q),(q,p))
                                  if min(r,s)>=0)
            if pairs:
                active = [r for r in (i,j,k,l,p,q) if r>=0]
                terms = [(r,s,matrix[r][s]) for r,s in pairs]
                special.append((active,terms,sum(u for _,_,u in terms)))
    # Use vertex 0 as an anchor. Count a loop twice in its incidence list.
    incident = [[j for j in block if j>=0] + ([block[c]] if block[c]>=0 else [])
                for c,block in enumerate(idx)]
    margins = []
    for i,((a,b),row,col) in enumerate(zip(labels,matrix,zip(*matrix))):
        other = [(idx[a][c],idx[b][c],sum(map(row.__getitem__,js)),sum(map(col.__getitem__,js)))
                 for c,js in enumerate(incident) if c]
        margins.append((idx[a][0],idx[b][0],sum(row),sum(col),other))

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong input length")
        d = [a-b for a,b in zip(x,y)]
        F,S = [0]*n,[0]*n
        for i,j,k,l,p,q,u,v,w,t,h,g,total in full:
            z = y[i]+y[j]+y[k]+y[l]+y[p]+y[q]
            A,B = u*(z+d[j]),v*(z+d[i])
            C,D = w*(z+d[l]),t*(z+d[k])
            E,G = h*(z+d[q]),g*(z+d[p])
            delta = A+B+C+D+E+G-total*z
            F[i]+=A
            F[j]+=B
            F[k]+=C
            F[l]+=D
            F[p]+=E
            F[q]+=G
            S[i]+=delta
            S[j]+=delta
            S[k]+=delta
            S[l]+=delta
            S[p]+=delta
            S[q]+=delta
        for active,terms,total in special:
            z = sum(y[r] for r in active)
            acc = 0
            for r,s,u in terms:
                value = u*(z+d[s])
                F[r] += value
                acc += value
            delta = acc-total*z
            for r in active:
                S[r] += delta
        for i,(a,b,left,right,other) in enumerate(margins):
            h0 = y[a]+y[b]
            F[i] -= left*(y[i]+h0+h0)
            base = right*d[i]
            S[i] -= base
            anchor = base+base
            for j,k,u,v in other:
                h = (y[j] if j>=0 else 0)+(y[k] if k>=0 else 0)
                if j<0 and k<0:
                    F[i] += u*h0
                else:
                    F[i] -= u*(h-h0)
                val = v*d[i]
                anchor -= val
                if j>=0:
                    S[j] -= val
                if k>=0:
                    S[k] -= val
            S[a] -= anchor
            S[b] -= anchor
        return F,[a-b for a,b in zip(F,S)]
    return apply
