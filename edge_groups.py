"""Two-column multiplication indexed by edges of a nearly complete graph."""
from itertools import combinations
from math import comb, isqrt
from four_layouts import direct


def order(n):
    if type(n) is not int or n<1:
        raise ValueError("Positive integer side required")
    return (isqrt(8*n-1)+3)//2


def counts(n):
    m = order(n)
    r = comb(m,2)-n
    groups = comb(m,4)-comb(r,3)
    adjacent = 3*comb(m,3)-2*r*(m-2)+comb(r,2)
    margins = n*(m-2)-comb(r,2)
    if r==m-2:  # The newest vertex has a single edge, incident to the row.
        margins -= m-2
    elif r==m-3:  # Both neighbours are the endpoints of one old edge.
        margins -= 1
    if n<6:
        return dict(n=n,m=m,r=r,products=2*n*n)
    return dict(n=n,m=m,r=r,groups=groups,adjacent=adjacent,margins=margins,
                products=n*n+groups+adjacent+2*margins+2*n)


def graph(n):
    m = order(n)
    edges = [(i,j) for j in range(m) for i in range(j)][:n]
    idx = [[-1]*m for _ in range(m)]
    for k,(a,b) in enumerate(edges):
        idx[a][b] = idx[b][a] = k
    return edges,idx


def prepare(matrix):
    n = len(matrix)
    if not n or any(len(row)!=n for row in matrix):
        raise ValueError("Nonempty square matrix required")
    if n<6:
        def small(x,y):
            if len(x)!=n or len(y)!=n:
                raise ValueError("Wrong input length")
            return direct(matrix,x,y)
        return small
    edges,idx = graph(n)
    m = len(idx)
    # For each edge i, sum over disjoint neighbours of an external vertex.
    # Use the transpose for the second correction channel.
    cols = list(zip(*matrix))
    margins = []
    for i,(a,b) in enumerate(edges):
        row,col = matrix[i],cols[i]
        for c in range(m):
            if c==a or c==b:
                continue
            j,k = idx[a][c],idx[b][c]
            if j==k==-1:
                continue
            js = [v for v in idx[c] if v>=0 and v!=j and v!=k]
            if js:
                margins.append((i,j,k,sum(map(row.__getitem__,js)),sum(map(col.__getitem__,js))))
    diag = [(matrix[i][i],sum(matrix[i])-matrix[i][i],
             matrix[i][i]-(sum(cols[i])-matrix[i][i])) for i in range(n)]
    adjacent = []
    for block in idx:
        for i,j in combinations((t for t in block if t>=0),2):
            u,v = matrix[i][j],matrix[j][i]
            adjacent.append((i,j,u,v,u+v))
    full,partial = [],[]
    for a,b,c,d in combinations(range(m),4):
        i,j,k,l,p,q = idx[a][b],idx[c][d],idx[a][c],idx[b][d],idx[a][d],idx[b][c]
        if min(i,j,k,l,p,q)>=0:
            u,v,w,t,h,g = matrix[i][j],matrix[j][i],matrix[k][l],matrix[l][k],matrix[p][q],matrix[q][p]
            full.append((i,j,k,l,p,q,u,v,w,t,h,g,u+v+w+t+h+g))
        else:
            pairs = [(r,s) for r,s in ((i,j),(k,l),(p,q)) if min(r,s)>=0]
            if not pairs:
                continue
            active = [e for e in (i,j,k,l,p,q) if e>=0]
            data = [(r,s,matrix[r][s],matrix[s][r]) for r,s in pairs]
            partial.append((active,data,sum(u+v for _,_,u,v in data)))

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong input length")
        d = [a-b for a,b in zip(x,y)]
        F = [a*x[i]-b*y[i] for i,(a,b,c) in enumerate(diag)]
        S = [c*d[i] for i,(a,b,c) in enumerate(diag)]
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
        # Every existing edge receives delta, even without a complement.
        for active,data,total in partial:
            z = sum(y[i] for i in active)
            acc = 0
            for i,j,u,v in data:
                A,B = u*(z+d[j]),v*(z+d[i])
                F[i]+=A
                F[j]+=B
                acc+=A+B
            delta = acc-total*z
            for i in active:
                S[i]+=delta
        for i,j,u,v,total in adjacent:
            A,B = u*(x[j]+y[i]),v*(x[i]+y[j])
            delta = A+B-total*(y[i]+y[j])
            F[i]+=A
            F[j]+=B
            S[i]+=delta
            S[j]+=delta
        for i,j,k,left,right in margins:
            v = right*d[i]
            if j<0:
                F[i]-=left*y[k]
                S[k]-=v
            elif k<0:
                F[i]-=left*y[j]
                S[j]-=v
            else:
                F[i]-=left*(y[j]+y[k])
                S[j]-=v
                S[k]-=v
        return F,[a-b for a,b in zip(F,S)]
    return apply
