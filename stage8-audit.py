"""Independent checks for the Stage 8 Python circuits and finite counts.

Uses only the standard library. No imports from earlier test suites.
Run with python -B stage8-audit.py in the source directory.
"""
from math import comb
import edge_groups as edge
import subset_groups as layer


def require(ok, label):
    if not ok:
        raise AssertionError(label)


class Linear:
    """A signed list of variables on either the matrix or vector side."""
    __slots__ = ("matrix", "ids")
    products = 0

    def __init__(self, matrix, ids):
        self.matrix = matrix
        self.ids = ids

    def __add__(self, other):
        if other == 0:
            return self
        require(isinstance(other, Linear) and self.matrix == other.matrix, "crossed inputs")
        return Linear(self.matrix, self.ids + other.ids)

    __radd__ = __add__

    def __sub__(self, other):
        require(isinstance(other, Linear) and self.matrix == other.matrix, "crossed inputs")
        return Linear(self.matrix, self.ids + tuple(-i for i in other.ids))

    def __mul__(self, other):
        require(self.matrix and isinstance(other, Linear) and not other.matrix, "factor order")
        Linear.products += 1
        return Expression(self, other, 0)


class Expression:
    """Delay expansion until one output at a time to limit peak storage."""
    __slots__ = ("left", "right", "op")

    def __init__(self, left, right, op):
        self.left, self.right, self.op = left, right, op

    def __add__(self, other):
        if other == 0:
            return self
        return Expression(self, other, 1)

    __radd__ = __add__

    def __sub__(self, other):
        return Expression(self, other, -1)

    def expand(self, width):
        out = {}
        stack = [(self, 1)]
        while stack:
            term, sign = stack.pop()
            if term.op:
                stack.append((term.left, sign))
                stack.append((term.right, sign*term.op))
                continue
            for a in term.left.ids:
                base = (abs(a)-1)*width
                factor = sign if a>0 else -sign
                for b in term.right.ids:
                    key = base+abs(b)-1
                    out[key] = out.get(key, 0) + (factor if b>0 else -factor)
        return {k:v for k,v in out.items() if v}


def verify(n, build, expected):
    matrix = [[Linear(True, (1+n*i+j,)) for j in range(n)] for i in range(n)]
    x = [Linear(False, (1+j,)) for j in range(n)]
    y = [Linear(False, (1+n+j,)) for j in range(n)]
    Linear.products = 0
    apply = build(matrix)
    require(Linear.products == 0, "product in setup")
    result = apply(x,y)
    require(Linear.products == expected, (n, Linear.products, expected))
    require(len(result)==2, "wrong column count")
    for k,col in enumerate(result):
        require(len(col)==n, "wrong row count")
        for i,expr in enumerate(col):
            # Codes distinguish every matrix entry and both input vectors.
            target = {(n*i+j)*(2*n)+k*n+j:1 for j in range(n)}
            require(expr.expand(2*n) == target, (n,k,i))
    return Linear.products


def independent_count(n):
    # Sum contributions vertex by vertex. All but one vertex form a clique.
    if n<6:
        return 2*n*n
    k = 1
    while comb(k+1,2)<n:
        k += 1
    b = n-comb(k,2)
    degrees = [k]*b + [k-1]*(k-b) + [b]
    pairs = sum(comb(v,2) for v in degrees)
    groups = comb(k,4) + sum(comb(b,i)*comb(k-b,3-i) for i in (1,2,3))
    # For external vertex u a candidate edge must touch a neighbour of u
    # while leaving at least one neighbour outside the edge.
    margins = 0
    for degree in degrees:
        available = n-degree
        if degree<2:
            continue
        if degree==b and b<k-1:  # newest vertex, if unique in degree
            available -= comb(k-b,2)
        if degree==2:
            # Two neighbours of a degree-two vertex in this range are adjacent.
            available -= 1
        margins += available
    return n*n + 2*n + pairs + groups + 2*margins


def main():
    cases = [(4,1),(6,2),(7,3),(8,4),(9,4),(10,5)]
    for m,t in cases:
        n = comb(m,t)
        q = comb(2*t,t)
        disjoint = q*comb(m,2*t)
        shared = sum(comb(m-t,j) for j in range(1,t))
        count = n*n+2*n+disjoint//q+(n*(n-1)-disjoint)//2+2*n*shared
        require(count==layer.counts(m,t)["products"],(m,t))
        verify(n,lambda M: layer.prepare(M,m,t),count)
        print("verified complete",m,t,"side",n,"products",count,flush=True)
    for n in [1,2,5,6,7,8,9,10,11,12,13,14,15,16,21,22,27,28,29,44,45,46,54,55,56,64]:
        verify(n,edge.prepare,independent_count(n))
    print("verified 27 edge shapes")
    below = False
    transitions = []
    for n in range(1,4097):
        count = independent_count(n)
        require(count == edge.counts(n)["products"],("edge count",n,count))
        less = 4*count < 5*n*n
        if n>=6:
            m = edge.order(n)
            r = comb(m,2)-n
            b = m-1-r
            adjustment = m-2 if b==1 else 1 if b==2 else 0
            base = m*(m-1)*(-m*m+65*m-84)//12
            gap = base+(m*m-17*m+24)*r-4*comb(r+1,3)-r*r-8*adjustment
            require(gap==4*count-5*n*n, ("expanded gap",n))
        if less!=below:
            transitions.append(n)
            print("threshold change",n,"below",less,"4P-5n^2",4*count-5*n*n)
        below = less
    require(transitions==[2014,2018,2071,2087,2128,2160,2183],transitions)
    for t in range(2,6):
        m = next(i for i in range(2*t,501)
                 if 4*layer.counts(i,t)["products"] < 5*comb(i,t)**2)
        print("first complete layer below 5/4",t,m,comb(m,t))


if __name__=="__main__":
    main()
