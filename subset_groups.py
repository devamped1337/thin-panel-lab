"""General fixed subset size. Clarity-first reference on complete layers."""
from itertools import combinations
from math import comb


def counts(m,t):
    if type(t)!=int or type(m)!=int or t<1 or m<2*t:
        raise ValueError("Require integers m >= 2t >= 2")
    n = comb(m,t)
    disjoint = n*comb(m-t,t)
    groups = comb(m,2*t)
    paired = (n*(n-1)-disjoint)//2
    margins = n*sum(comb(m-t,k) for k in range(1,t))
    return dict(n=n, disjoint=disjoint, groups=groups, paired=paired, margins=margins,
                products=n*n+groups+paired+2*margins+2*n)


def subsets(S,k):
    return map(frozenset,combinations(sorted(S),k))


def prepare(matrix,m,t):
    n = counts(m,t)["n"]
    if len(matrix)!=n or any(len(r)!=n for r in matrix):
        raise ValueError("Expected square matrix of side binomial(m,t)")
    U = frozenset(range(m))
    labels = list(subsets(U,t))
    index = {A:i for i,A in enumerate(labels)}
    groups,pairs,diag,margins = [],[],[],[]
    for T in subsets(U,2*t):
        members = [(index[A],index[T-A]) for A in subsets(T,t)]
        terms = [(i,j,matrix[i][j]) for i,j in members]
        groups.append((terms,sum(v for _,_,v in terms)))
    for i,A in enumerate(labels):
        row,col = 0,0
        # Key each lower-order sum by an external, nonempty proper subset of B.
        left,right = {},{}
        for j,B in enumerate(labels):
            if i==j:
                continue
            row += matrix[i][j]
            col += matrix[j][i]
            if A & B:
                if i<j:
                    pairs.append((i,j,matrix[i][j],matrix[j][i],matrix[i][j]+matrix[j][i]))
            else:
                for k in range(1,t):
                    for W in subsets(B,k):
                        left[W] = left.get(W,0)+matrix[i][j]
                        right[W] = right.get(W,0)+matrix[j][i]
        diag.append((matrix[i][i],row,matrix[i][i]-col))
        for W in left:
            neighbours = [index[W|J] for J in subsets(A,t-len(W))]
            margins.append((i,neighbours,left[W],right[W]))

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong input length")
        d = [a-b for a,b in zip(x,y)]
        F = [u*x[i]-v*y[i] for i,(u,v,w) in enumerate(diag)]
        S = [w*d[i] for i,(u,v,w) in enumerate(diag)]
        for terms,total in groups:
            z = sum(y[i] for i,_,_ in terms)
            acc = 0
            for i,j,u in terms:
                p = u*(z+d[j])
                F[i] += p
                acc += p
            delta = acc-total*z
            for i,_,_ in terms:
                S[i] += delta
        for i,j,u,v,total in pairs:
            p,q = u*(x[j]+y[i]),v*(x[i]+y[j])
            delta = p+q-total*(y[i]+y[j])
            F[i] += p
            F[j] += q
            S[i] += delta
            S[j] += delta
        for i,neighbours,left,right in margins:
            F[i] -= left*sum(y[j] for j in neighbours)
            value = right*d[i]
            for j in neighbours:
                S[j] -= value
        return F,[a-b for a,b in zip(F,S)]
    return apply
