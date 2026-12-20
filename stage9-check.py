"""Exact circuit audit plus an independent enumeration of all threshold transitions."""
from math import comb
from pathlib import Path
from random import Random
from runpy import run_path
import edge_groups
import multiset_groups as multi
from four_layouts import direct

here = Path(__file__).resolve().parent
verify = run_path(str(here/"stage8-audit.py"))["verify"]
Mat = run_path(str(here/"stage5-proof.py"))["Mat"]


def check(ok,detail):
    if not ok:
        raise AssertionError(detail)


def circuit_tests():
    rng = Random(907)
    total = 0
    for n in [*range(1,43),45,55,56,64,78]:
        total += verify(n,multi.prepare,multi.counts(n)["products"])
        def vec():
            return [Mat(*(rng.randrange(101) for _ in range(4))) for _ in range(n)]
        matrix = [vec() for _ in range(n)]
        f = multi.prepare(matrix)
        for _ in range(2):
            x,y = vec(),vec()
            check(f(x,y)==direct(matrix,x,y),("noncommuting",n))
    print("47 symbolic plans,",total,"products, 94 noncommuting comparisons")
    for call in (lambda:multi.prepare([]),lambda:multi.prepare([[1,2]]),
                 lambda:multi.prepare([[1]])([], [1]),lambda:multi.counts(True)):
        try:
            call()
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")


def census():
    # Enumerate unordered label pairs incrementally. The key is the literal
    # sorted 4-multiset, encoded in base 100. No formula for partial layers.
    seen,labels = set(),[]
    m = 0
    for b in range(68):
        m += 1
        for a in range(m):
            labels.append((a,b))
            for c,d in labels:
                u,v,w = sorted((a,c,d))
                seen.add(((u*100+v)*100+w)*100+b)
            n = len(labels)
            count = multi.counts(n)
            check((count["groups"],count["m"])==(len(seen),m),("unions",n))
            check(count["products"]==n*n+len(seen)+2*m*n,("products",n))
    print("Enumerated",len(seen),"unions through side",n)


def simple_graph_bound():
    # Costs scaled by 12, excluding the n^2 primary term.
    from math import isqrt
    for n in range(1,2008):
        minimum = 12*n
        for s in range(n):
            d = n-1-s
            c = s//2
            t = (1+isqrt(1+8*d))//2
            # Minimum over all integer l>=0 of 24*l+3*max(0,d-C(l,2)).
            penalty = min(3*d,24*t+3*(d-comb(t,2)),24*(t+1))
            cost = 24+6*s+2*d+max(0,d-comb(c,2))+penalty
            minimum = min(minimum,cost)
        check(minimum>=3*n if n<=2006 else minimum==3*n-1,("edge bound",n,minimum))
    print("Simple graph lower bound excludes every side through 2006")


def close_edge_gap():
    # A strict win needs a below-average charge on at least one edge.
    # Keep s and l explicit. A deficit also limits the number of non-full partners.
    full = comb(64,4)+3*comb(64,3)+2*2016*62+2*2016
    gaps = []
    for n in range(2007,2014):
        h = 2016-n
        for s in range(n):
            d = n-1-s
            base = 24+6*s+2*d
            if base>=3*n:
                continue
            for l in range((3*n-base-1)//24+1):
                slack = 3*n-base-24*l
                if max(0,d-comb(s//2,2))+3*max(0,d-comb(l,2))>=slack:
                    continue
                check(s in (124,125) and l==62,("local",n,s,l))
                check(d-comb(61,2)>=slack,("common",n,s))
                check((s-124)+slack-1<=9-h,("exterior",n,s))
        for q in range(10-h):
            r = h+q
            lost = comb(r,3)+61*(comb(r,2)//3)
            lower = full-2*h-248*r-2*comb(r,2)-lost+q*(n-q-63*q)
            gaps.append(4*lower-n*n)
            check(gaps[-1]>0,("core",n,q,gaps[-1]))
    print("Simple graph bound through 2013, minimum core slack x4",min(gaps))


def thresholds():
    changes = [[],[]]
    previous = [False,False]
    for n in range(1,4097):
        c = multi.counts(n)
        a,p = edge_groups.counts(n)["products"],c["products"]
        for i,q in enumerate((a,p)):
            win = 4*q<5*n*n
            if win!=previous[i]:
                changes[i].append(n)
                previous[i] = win
        if n>=6:
            b = c["b"]
            k = c["m"]-bool(b)
            e = k if b==1 else int(b==2)
            gap = (comb(k+2,3)-2*(k+1-b)*k-comb(b+1,2)-2*e if b
                   else k*(k+1)*(k-4)//6)
            check(a-p==gap,("matched gap",n,a-p,gap))
            check(n<=56 or a>p,("dominance",n))
        if not c["b"]:
            m = c["m"]
            check(6*(4*p-5*n*n)==n*(-m*m+55*m+12),("complete",m))
    check(changes==[[2014,2018,2071,2087,2128,2160,2183],
                    [1592,1597,1642,1658,1693,1724,1742]],changes)
    for k in range(67,100):
        bound = 4*comb(k+4,4)+8*(k+1)*comb(k+2,2)-comb(k+1,2)**2
        check(12*bound==(k+1)*(-k**3+63*k*k+196*k+144) and bound<0,k)
    print("Strict threshold switches through 4096",changes)


if __name__=="__main__":
    thresholds()
    circuit_tests()
    census()
    simple_graph_bound()
    close_edge_gap()
