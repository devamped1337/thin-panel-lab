"""Compare both native plans against unbounded Python arithmetic."""
from exact10 import prepare
from random import Random
from operator import mul
from multiset_groups import counts

rng = Random(101010)


def check(n,bits,fixed=False):
    radix = 48 if fixed else (54 if n<=512 else 52)
    k = (8*((bits+8)//8)+radix-1)//radix
    top = 1<<(8*(k*radix//8)-1)
    def vec():
        return [rng.choice((-top,top-1,0,-1,1,rng.randrange(-top,top))) for _ in range(n)]
    matrix = [vec() for _ in range(n)]
    plans = [prepare(matrix,bits,grouped,fixed48=fixed) for grouped in (False,True)]
    for x,y in ((vec(),vec()),([top-1]*n,[-top]*n)):
        expected = tuple([sum(map(mul,row,v)) for row in matrix] for v in (x,y))
        for plan in plans:
            if plan(x,y)!=expected:
                raise ArithmeticError((n,bits))


if __name__=="__main__":
    cases = [(n,(1,47,48,64,95,96,193)[n%7]) for n in range(1,80)]
    cases += [(n,b) for n in (1,6,7,9,21,22,45) for b in (2048,4096,4127)]
    cases += [(128,64),(256,96),(512,55),(513,55),(2048,16)]
    for n,bits in cases:
        check(n,bits)
    for n,bits in cases[:100]:
        check(n,bits,True)
    for n in range(1,2049):
        from math import isqrt
        if (isqrt(8*n-1)+1)//2!=counts(n)["m"]:
            raise AssertionError(n)
    for f in (lambda:prepare([],1),lambda:prepare([[0]],0),lambda:prepare([[0]],4128),
              lambda:prepare([[0,1]],1),lambda:prepare([[1<<47]],1),
              lambda:prepare([[1]],1)([1],[]),lambda:prepare([[1]],1)([0],[1<<47])):
        try:
            f()
        except (ValueError,OverflowError):
            continue
        raise AssertionError("Bad input accepted")
    print((len(cases)+100)*4,"exact comparisons, 2048 label counts, 7 rejection cases")
