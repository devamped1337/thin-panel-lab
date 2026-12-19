"""Native correctness and dispatch regression tests. Run after build15.py."""
from random import Random
from unittest.mock import patch

import select15 as s


def check(ok,detail):
    if not ok:
        raise ArithmeticError(detail)


def rejects(error,f,*args):
    try:
        f(*args)
    except error:
        return
    raise AssertionError((error,f))


def verify(plan,a,x,y):
    expected = tuple([sum(u*v for u,v in zip(row,col)) for row in a] for col in (x,y))
    check(plan(x,y)==expected,("wrong answer",len(a),plan.last))
    return 2*len(a)


def main():
    check(s._native(),"native build missing")
    rng = Random(150071)
    count = 0
    for w in range(1,514):
        bits = max(1,8*w-8)
        end = 1<<(8*w-1)
        n = 24
        vals = [-end,end-1,-1,0,1]+[rng.randrange(-end,end) for _ in range(n-5)]
        a = [[0]*n for _ in range(n)]
        a[0] = vals[:]
        x = vals[::-1]
        y = [rng.randrange(-end,end) for _ in range(n)]
        name,p = s.prepare(a,bits,max_workers=1,allow_gmp=False)
        try:
            count += verify(p,a,x,y)
            check(p.last=="V1", (w,p.last))
            rejects(OverflowError,p,[end]+x[1:],y)
            rejects(OverflowError,p,x,[-end-1]+y[1:])
        finally:
            p.close()
    for n,bits in [(1,256),(7,513),(33,4096),(512,256)]:
        end = 1<<(8*((bits+8)//8)-1)
        # Long carry chains and cancellation with every term at the signed boundary.
        a = [[-end]*n if i==0 else [end-1]*n if i==1 else [0]*n for i in range(n)]
        x = [-end]*n
        y = [end-1 if i%2 else -end for i in range(n)]
        if n<12:
            x,y = [0]*n,[0]*n
        _,p = s.prepare(a,bits,allow_gmp=False)
        try:
            count += verify(p,a,x,y)
            check(p.last.startswith("V"),p.last)
        finally:
            p.close()
    for bits in (1024,4096):
        n = 32
        end = 1<<(8*((bits+8)//8)-1)
        full = [-end,end-1]*(n//2)
        small = [0,1,-1,0]*(n//4)
        _,p = s.prepare([full]*n,bits)
        try:
            for k,route in [(0,"V"),(4,"M"),(n,"D"),(4,"M")]:
                x = full[:k]+small[k:]
                count += verify(p,[full]*n,x,x[::-1])
                check(p.last.startswith(route),p.last)
        finally:
            p.close()
    n,bits = 32,1024
    full = [(1<<bits)-1]*n
    short = list(range(-16,16))
    a = [full[:] for _ in range(n)]
    _,p = s.prepare(a,bits,uses=3,max_workers=3,allow_gmp=False)
    a[0][0] = -1
    try:
        for x,y,route in [(short,short,"V"),(full,full,"D"),(short,full,"D"),(short,short,"V")]:
            count += verify(p,[full]*n,x,y)
            check(p.last.startswith(route) and p.last.endswith("1"),p.last)
        rejects(ValueError,p,short[:-1],full)
        rejects(TypeError,p,short,[False]*n)
    finally:
        p.close()
    p.close()
    rejects(RuntimeError,p,short,short)
    rejects(ValueError,s.prepare,[[1],[2]],20)
    rejects(ValueError,s.prepare,[[1]],1,0)
    rejects(TypeError,s.prepare,[[True]],10)
    for bad in (-129,128):
        rejects(OverflowError,s.prepare,[[bad]],7)
    with patch.object(s.exact13.prev,"gmp",side_effect=OSError):
        _,p = s.prepare(a,bits)
        try:
            x = full[:3]+short[3:]
            count += verify(p,a,x,x)
            check(p.last=="V4","missing GMP")
        finally:
            p.close()
    with patch.object(s,"_native",return_value=None):
        name,p = s.prepare([[4]],8,allow_gmp=False)
        try:
            check(name.startswith("D") and p([3],[-1])==([12],[-4]),"fallback")
        finally:
            p.close()
    print(count,"native scalar results, 513 signed widths, bounds, route changes and fallback passed")


if __name__=="__main__":
    main()
