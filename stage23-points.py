"""Reproduce the finite point-set search. Requires the lab Python modules."""
from itertools import combinations
from select23 import BASE,POINTS,interpolate

EXTRA = [(s*x,y) for x,y in ((3,1),(1,3),(3,2),(2,3),(4,1),(1,4)) for s in (1,-1)]


def score(pts):
    # Before weight splitting, at most three adjacent output blocks overlap
    # at one radix position. Bound the sum of the absolute inverse weights.
    k = (len(pts)-1)//2
    norm = max(sum(abs(x**j*y**(k-j)) for j in range(k+1)) for x,y in pts)
    scale,inv = interpolate(pts)
    sums = [sum(map(abs,col)) for col in zip(*inv)]
    worst = max(sum(sums[i:i+3]) for i in range(len(sums)-2))
    return worst,scale,norm,max(abs(x) for row in inv for x in row)


if __name__=="__main__":
    for d in (7,8):
        candidates = [(score(BASE+extra),extra)
                      for extra in combinations(EXTRA,2*d-1-len(BASE))]
        record,chosen = min(candidates)
        if POINTS[d]!=BASE+chosen:
            raise ValueError("Search does not reproduce the selected points")
        print(d,len(candidates),record,chosen)
