"""Exact boundaries, input validation, odd partitions and concurrent read-only reuse."""
from concurrent.futures import ThreadPoolExecutor
from operator import mul
from random import Random
from exact12 import GMP,prepare,layout

rng = Random(121200)


def check(n,bits,workers):
    top = 1<<(((bits+8)//8)*8-1)
    def vec():
        return [rng.choice((-top,top-1,0,1,-1,rng.randrange(-top,top))) for _ in range(n)]
    a = [vec() for _ in range(n)]
    vectors = [(vec(),vec()),([-top]*n,[top-1]*n)]
    answers = [tuple([sum(map(mul,row,v)) for row in a] for v in pair) for pair in vectors]
    for d in (0,1,2):
        f = prepare(a,bits,d,workers) if d else GMP(a,bits,workers)
        if d:
            _,t,_ = layout(n,bits,d)
            if f.matrix_bytes!=4*n*n*t*(1<<d):
                raise ArithmeticError("matrix storage")
        try:
            if workers>1:
                with ThreadPoolExecutor(2) as pool:
                    outputs = list(pool.map(lambda pair:f(*pair), vectors))
            else:
                outputs = [f(*pair) for pair in vectors]
            if outputs!=answers:
                raise ArithmeticError((n,bits,d,workers))
        finally:
            f.close()


def extreme(n,bits,depth):
    w,t,r = layout(n,bits,depth)
    k = (1<<depth)*t
    # Opposite nearly maximal digits in each Karatsuba difference.
    val = sum(((-(1<<(r-1))) if j//t in (0,3) else (1<<(r-1))-1)<<(j*r)
              for j in range(min(k-1,(8*w-2)//r)))
    a = [[val]*n]*n
    f = prepare(a,bits,depth,4)
    try:
        ref = n*val*val
        if f([val]*n,[-val]*n)!=([ref]*n,[-ref]*n):
            raise ArithmeticError((n,bits,depth))
    finally:
        f.close()


if __name__=="__main__":
    count = 0
    for n in range(1,513):
        for w in range(1,514):
            for depth in (1,2):
                width,t,r = layout(n,max(1,8*w-8),depth)
                k = t*(1<<depth)
                if not (width==w and k*r>8*w and n*t*(1<<(2*(r+depth-1)))<=1<<53
                        and ((2*k+1)*r//8)*8>=16*w+9):
                    raise ArithmeticError((n,w,depth))
                count+=1
    cases = [(n,b,1) for n in (1,2,3,7,16,17) for b in
             (1,7,8,15,16,31,53,63,64,127,255,511,1023,1024,2048,4095,4096)]
    cases += [(3,64,8),(19,65,4),(31,4096,4),(37,1024,8),(129,511,2),(512,32,4)]
    for params in cases:
        check(*params)
    for d in (1,2):
        extreme(512,1024,d)
        extreme(256,4096,d)
    for f in (lambda:prepare([],16),lambda:prepare([[1]],0),lambda:prepare([[0]],4097),
              lambda:prepare([[0,1]],8),lambda:prepare([[128]],7),
              lambda:prepare([[1]],7)([1],[]),lambda:prepare([[1]],7)([128],[1]),
              lambda:prepare([[0]],1,3),lambda:layout(513,1,1),
              lambda:GMP([[0]],8,0),lambda:prepare([[0]],8,2,9),lambda:GMP([[128]],7)):
        try:
            f()
        except (ValueError,OverflowError):
            continue
        raise ArithmeticError("invalid input accepted")
    print(count,"layout checks,",6*len(cases)+4,"exact comparisons, 12 rejection cases")
