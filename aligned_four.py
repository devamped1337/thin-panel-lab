"""Stage 7. Pair coincident corrections after block-local coordinate changes."""
from tiled_four import counts as tiled_counts, corrections as tiled_corrections, marginals


def counts(radices):
    a,b,c = radices
    if a!=b or min(radices)<1:
        raise ValueError("Expected (m,m,c)")
    s = a*b*c
    result = tiled_counts(radices)
    # Merge both channels at each duplicate (output row, input column).
    saved = 8*(s*a+a*c)
    result["products"] -= saved
    result["prepare_add"] += saved
    result["apply_add"] -= saved
    return result


def exchange(s,m,c):
    return [(r//c%m*m+r//(m*c))*c+r%c for r in range(s)]


def corrections(matrix, radices, aligned=True):
    """Reference construction. Map each old bucket back to physical coordinates."""
    a,b,c = radices
    s = a*b*c
    if aligned and a!=b:
        raise ValueError("Expected (m,m,c)")
    perm = exchange(s,a,c) if aligned else range(s)
    # In a virtual matrix, swap top digits of rows in the right half,
    # and of columns in the bottom half. Reindex each quadrant separately.
    virtual = []
    for i in range(2*s):
        r = i//s*s+perm[i%s]
        if i<s:
            virtual.append(matrix[i][:s]+matrix[r][s:])
        else:
            virtual.append([matrix[i][j] for j in perm]+[matrix[r][s+j] for j in perm])
    grouped = [{} for _ in range(2*s)]
    it = iter(tiled_corrections(virtual,radices))
    for h in range(4):
        for axis,base in enumerate(radices):
            k = h^(axis+1)
            for _ in range(s*base):
                i,j,left,right = next(it)
                if h%2:
                    i = i//s*s+perm[i%s]
                if k//2:
                    j = j//s*s+perm[j%s]
                row = grouped[i]
                if j in row:
                    f,d = row[j]
                    left,right = left+f,right+d
                row[j] = left,right
    return [(i,j,f,d) for i,row in enumerate(grouped) for j,(f,d) in row.items()]


def merged(matrix, radices):
    """Build both channels directly from physical row and column marginals."""
    m,_,c = radices
    s = m*m*c
    rows,cols = [],[]
    for block in range(4):
        i,j = block//2*s,block%2*s
        part = [r[j:j+s] for r in matrix[i:i+s]]
        rows.append([marginals(row,m,m,c) for row in part])
        cols.append([marginals(col,m,m,c) for col in zip(*part)])
    out = []
    for H in (0,1):
        for D in (0,1):
            l0,l1 = rows[2*H+1-D],rows[2*H+D]
            r0,r1 = cols[2*H+D],cols[2*(1-H)+D]
            step,other = (m*c,c) if H==0 else (c,m*c)
            for r in range(s):
                i,j,z = r//(m*c),r//c%m,r%c
                p,q = (i,j) if D==0 else (j,i)
                base = p*other+z
                third = p*step+q*other
                left0,left1,last = l0[r][H],l1[r][1-H],l0[r][2]
                row = H*s+r
                for v in range(m):
                    t = base+v*step
                    left = left0[v]+left1[v]
                    right = r0[t][D][q]+r1[t][1-D][q]
                    if i==j and v==p:
                        left += last[z]
                        right += r1[t][2][z]
                    out.append((row,D*s+t,left,right))
                for w in range(c):
                    if i==j and w==z:
                        continue
                    t = third+w
                    out.append((row,D*s+t,last[w],r1[t][2][z]))
    return out


def prepare(matrix, radices):
    if len(radices)!=3 or any(type(t) is not int or t<1 for t in radices):
        raise ValueError("Need three positive radices")
    a,b,c = radices
    if a!=b:
        raise ValueError("Expected (m,m,c)")
    s,n = a*b*c,2*a*b*c
    if len(matrix)!=n or any(len(row)!=n for row in matrix):
        raise ValueError("Expected a square matrix of side 2abc")
    corr = merged(matrix,radices)
    tiles = []
    # Divisions below are applied to the high digit's stride (b*c).
    for i in range(0,s,b*c):
        for u in range(0,s,b*c):
            for j in range(0,b*c,c):
                for v in range(0,b*c,c):
                    f,g,h,l = i+j,s+v*b+u//b,v*b+i//b,s+u+j
                    p,q = u+v,s+j*b+i//b
                    pack = []
                    for k in range(c):
                        r0,r3 = matrix[f+k],matrix[g+k]
                        for w in range(c):
                            m0,m3 = r0[p+w],r3[q+w]
                            m1,m2 = matrix[h+w][l+k],matrix[l+w][h+k]
                            pack.append((m0,m3,m1,m2,m0+m3+m1+m2))
                    tiles.append((f,g,h,l,p,q,pack))
    axis = range(c)

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong right-hand side length")
        d = [x[i]-y[i] for i in range(n)]
        F,S = [0]*n,[0]*n
        for f,g,h,l,p,q,pack in tiles:
            terms = [(x[p+w]+y[q+w],y[p+w]+x[q+w],y[p+w]+y[q+w])
                     for w in axis]
            idx = 0
            across = [0]*c
            for k in axis:
                a1,a2,b12 = x[l+k]+y[h+k],x[h+k]+y[l+k],y[l+k]+y[h+k]
                t = 0
                for w in axis:
                    a0,a3,b03 = terms[w]
                    m0,m3,m1,m2,total = pack[idx]
                    idx += 1
                    p0,p3 = m0*(a0+b12),m3*(a3+b12)
                    p1,p2 = m1*(a1+b03),m2*(a2+b03)
                    z = (p0+p3)+(p1+p2)-total*(b03+b12)
                    F[f+k] += p0
                    F[g+k] += p3
                    F[h+w] += p1
                    F[l+w] += p2
                    t += z
                    across[w] += z
                S[f+k] += t
                S[g+k] += t
            for w in axis:
                S[h+w] += across[w]
                S[l+w] += across[w]
        for i,j,left,right in corr:
            F[i] -= left*y[j]
            S[i] -= right*d[j]
        return F,[F[i]-S[i] for i in range(n)]
    return apply
