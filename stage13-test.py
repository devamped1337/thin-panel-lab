"""Exercise the CPython 3.12 adapter, sign boundaries, fallback and selector."""
from random import Random
from operator import mul
from unittest.mock import patch
import exact13 as e
import select13 as select

rng = Random(131305)


def reject(fn):
    try:
        fn()
    except (TypeError,ValueError,OverflowError):
        return
    raise AssertionError("Accepted invalid input")


def test(n,bits,d,workers):
    top = 1<<(8*((bits+8)//8)-1)
    def v():
        return [rng.choice((-top,top-1,-1,0,1,rng.randrange(-top,top))) for _ in range(n)]
    a = [v() for _ in range(n)]
    a[0][0] = -top
    a[-1][-1] = top-1
    pairs = [(v(),v()),([-top]*n,[top-1]*n)]
    targets = [tuple([sum(map(mul,row,z)) for row in a] for z in pair) for pair in pairs]
    f = e.prepare(a,bits,d,workers)
    a[0][0] = 0
    del a
    try:
        for pair,ref in zip(pairs,targets):
            if f(*pair)!=ref:
                raise ArithmeticError((n,bits,d,workers))
    finally:
        f.close()


if __name__=="__main__":
    if not e.adapter():
        raise RuntimeError("Use the Stage 13 CPython 3.12 build for the adapter audit")
    count = 0
    for w in range(1,514):
        bits = max(1,8*w-8)
        cap = 1<<(8*w-1)
        for d in (1,2):
            test(3,bits,d,1)
            count+=2
        for invalid in (-cap-1,cap):
            reject(lambda:e.prepare([[invalid]],bits))
    for n,b in ((17,128),(33,1024),(64,4096),(129,255),(512,8)):
        for d in (1,2):
            test(n,b,d,4)
            count+=2
    with patch.object(e,"adapter",return_value=None):
        test(9,1024,1,2)
        count+=2
    for bad in ([],[[1,2]],[[True]],[[None]],[[3.0]],[[object()]]):
        reject(lambda:e.prepare(bad,8))
    reject(lambda:e.prepare([[1,2],[3,128]],7,1,2))
    for n,b in ((12,128),(48,256),(96,1024),(128,2048),(200,4096)):
        for calls in (1,3,100):
            for workers in (1,4):
                m = select.choose(n,b,calls,workers,False)
                if m.startswith("G") or int(m[-1])>workers:
                    raise ArithmeticError("selector cap")
    for uses in (1,3):
        a = [[i-j for i in range(96)] for j in range(96)]
        method,f = select.prepare(a,1024,uses)
        try:
            if method!=select.choose(96,1024,uses) or f([1]*96,[-1]*96)!=(
                list(map(sum,a)),[-sum(row) for row in a]):
                raise ArithmeticError("selector result")
            count+=1
        finally:
            f.close()
    print(count,"exact output checks, 1033 invalid input cases, 30 worker and backend checks")
