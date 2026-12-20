"""Stage 6. Exact tiled two-column multiplication, with ordered products."""
from four_layouts import counts as original


def counts(radices):
    a,b,c = radices
    s = a*b*c
    result = original(radices)
    result["prepare_add"] = 3*s*s + 8*s*(2*s+a*b-a-b-c)
    result["apply_add"] = 15*s*s + 10*s*s//c + 8*s*(a+b+c) + 4*s
    return result


def marginals(v, a, b, c):
    """Three sets of sums for an abc-vector, sharing the ab partials."""
    def reduce1(seq):
        return sum(seq[1:], seq[0])
    ab = [reduce1(v[i:i+c]) for i in range(0,len(v),c)]
    return ([reduce1(ab[i:i+b]) for i in range(0,a*b,b)],
            [reduce1(ab[j::b]) for j in range(b)],
            [reduce1(v[k::c]) for k in range(c)])


def corrections(matrix, bases):
    a,b,c = bases
    s = a*b*c
    rows, columns = [], []
    for h in range(4):
        i,j = h//2*s, h%2*s
        block = [r[j:j+s] for r in matrix[i:i+s]]
        rows.append([marginals(v,a,b,c) for v in block])
        columns.append([marginals(v,a,b,c) for v in zip(*block)])
    # For layout h its free column digits, except the shared digit,
    # are exactly the two row digits summed out of block k.
    for h in range(4):
        for axis,(base,step) in enumerate(zip(bases,(b*c,c,1))):
            k = h ^ (axis+1)
            for r in range(s):
                fixed = r//step%base
                start = r-fixed*step
                for digit,left in enumerate(rows[h][r][axis]):
                    t = start+digit*step
                    yield h//2*s+r, k%2*s+t, left, columns[k][t][axis][fixed]


def prepare(matrix, radices):
    if len(radices)!=3 or any(type(t) is not int or t<1 for t in radices):
        raise ValueError("Need three positive radices")
    a,b,c = radices
    s,n = a*b*c,2*a*b*c
    if len(matrix)!=n or any(len(row)!=n for row in matrix):
        raise ValueError("Expected a square matrix of side 2abc")
    corr = list(corrections(matrix,radices))
    tiles = []
    # Bases for row 0, row 3, row 1, row 2. Column bases are
    # respectively row 3 - s, row 0 + s, row 2 and row 1.
    for i in range(0,s,b*c):
        for u in range(0,s,b*c):
            for j in range(0,b*c,c):
                for v in range(0,b*c,c):
                    f,g,h,l = i+j,s+u+v,i+v,s+u+j
                    pack = []
                    for k in range(c):
                        r0,r3 = matrix[f+k],matrix[g+k]
                        for w in range(c):
                            m0,m3 = r0[g-s+w],r3[f+s+w]
                            m1,m2 = matrix[h+w][l+k],matrix[l+w][h+k]
                            pack.append((m0,m3,m1,m2,m0+m3+m1+m2))
                    tiles.append((f,g,h,l,pack))
    axis = range(c)

    def apply(x,y):
        if len(x)!=n or len(y)!=n:
            raise ValueError("Wrong right-hand side length")
        d = [x[i]-y[i] for i in range(n)]
        F,S = [0]*n,[0]*n
        for f,g,h,l,pack in tiles:
            p,q = g-s,f+s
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
