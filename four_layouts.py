"""Four digit layouts for M[x y]. Matrix entries stay left of vector entries."""
from itertools import product


def counts(radices):
    a,b,c = radices
    s = a*b*c
    n = 2*s
    cross = 8*s*(a+b+c)
    return dict(n=n, direct=2*n*n, hopcroft_kerr=(3*n*n+n)//2,
                pair=3*n*(n+1)//2, products=5*s*s+cross,
                prepare_add=27*s*s, apply_add=19*s*s+cross+4*s)


def geometry(radices):
    a,b,c = radices
    s = a*b*c
    parts = [(i*b*c,j*c,k) for i,j,k in product(range(a),range(b),range(c))]
    for r,(i,j,k) in enumerate(parts):
        for col,(u,v,w) in enumerate(parts):
            yield ((r,i+v+w,s+u+j+w,s+u+v+k),
                   (col,s+u+j+k,i+v+k,s+i+j+w))


def prepare(matrix, radices):
    """Return a reusable plan. Inputs are a list of rows and two separate vectors."""
    if len(radices)!=3 or any(type(t) is not int or t<1 for t in radices):
        raise ValueError("Need three positive radices")
    a,b,c = radices
    s = a*b*c
    n = 2*s
    if len(matrix)!=n or any(len(row)!=n for row in matrix):
        raise ValueError("Expected a square matrix of side 2abc")
    strides = (b*c,c,1)
    # For h XOR k = 1, 2, 3 the common column digit is 0, 1, 2.
    buckets = []
    for h in range(4):
        for j,(base,step) in enumerate(zip(radices,strides)):
            k = h^(j+1)
            buckets.append((h,k,base,step,[0]*(s*base),[0]*(s*base)))
    cells = []
    for rows,cols in geometry(radices):
        vals = tuple(matrix[r][v] for r,v in zip(rows,cols))
        u,v,w,t = vals
        cells.append((*rows,*cols,u,v,w,t,u+v+w+t))
        for h,k,base,step,left,right in buckets:
            idx = (rows[h]%s)*base+(cols[h]//step)%base
            left[idx] += vals[h]
            right[idx] += vals[k]
    corrections = []
    for h,k,base,step,left,right in buckets:
        for r in range(s):
            start = (k%2)*s + r - ((r//step)%base)*step
            for digit in range(base):
                idx = r*base+digit
                corrections.append(((h//2)*s+r,start+step*digit,left[idx],right[idx]))

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong right-hand side length")
        d = [x[i]-y[i] for i in range(n)]
        first,delta = [0]*n,[0]*n
        for i,j,k,l,p,q,r,t,u,v,w,bottom,total in cells:
            z = y[p]+y[q]+y[r]+y[t]
            p0 = u*(z+d[p])
            p1 = v*(z+d[q])
            p2 = w*(z+d[r])
            p3 = bottom*(z+d[t])
            shared = p0+p1+p2+p3-total*z
            first[i] += p0
            first[j] += p1
            first[k] += p2
            first[l] += p3
            delta[i] += shared
            delta[j] += shared
            delta[k] += shared
            delta[l] += shared
        for i,j,left,right in corrections:
            first[i] -= left*y[j]
            delta[i] -= right*d[j]
        return first,[first[i]-delta[i] for i in range(n)]
    return apply


def direct(matrix,x,y):
    first,second = [],[]
    for row in matrix:
        u=v=0
        for a,b,c in zip(row,x,y):
            u += a*b
            v += a*c
        first.append(u)
        second.append(v)
    return first,second


def pair(matrix):
    """Two-column formula from METHOD.md for a same-language comparison."""
    n=len(matrix)
    row=list(map(sum,matrix))
    col=list(map(sum,zip(*matrix)))
    diag=[matrix[i][i] for i in range(n)]
    cells=[(i,j,matrix[i][j],matrix[j][i],matrix[i][j]-matrix[j][i])
           for i in range(n) for j in range(i+1,n)]
    def apply(x,y):
        xy=[a+b for a,b in zip(x,y)]
        u=[a*b for a,b in zip(diag,xy)]
        v=u.copy()
        for i,j,a,b,t in cells:
            p=a*(x[j]+y[i])
            q=b*(x[i]+y[j])
            r=t*(y[j]-y[i])
            u[i]+=p
            u[j]+=q
            v[i]+=q+r
            v[j]+=p+r
        for i in range(n):
            z=row[i]*y[i]
            u[i]-=z
            v[i]+=z-col[i]*xy[i]
        return u,v
    return apply
