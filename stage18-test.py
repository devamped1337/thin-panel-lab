"""Algebra, range and end-to-end checks for the opt-in Stage 18 plan."""
import ast
import ctypes as c
from pathlib import Path
from random import Random
import re
from unittest.mock import patch

import select18 as s


def check(ok,detail):
    if not ok:
        raise AssertionError(detail)


def rejects(error,f,*args):
    try:
        f(*args)
    except error:
        return
    raise AssertionError(error)


def proof():
    source = Path(__file__).with_name("exact18.c").read_text()
    def table(name):
        data = re.search(r"static const int "+name+r"[^=]+=(.*?);",source)[1]
        return ast.literal_eval(data.replace("{","[").replace("}","]"))
    a,r = table("weights3"),table("recomb3")
    for i in range(3):
        for j in range(3):
            for h in range(5):
                check(sum(r[p][h]*a[p][i]*a[p][j] for p in range(5))==6*(h==i+j),(i,j,h))
    norms = [sum(map(abs,row)) for row in a]
    for n in range(1,513):
        for norm in norms:
            step = (1<<15)//(n*norm**2)
            check(step and n*step*norm**2*(1<<38)<=1<<53,(n,norm))
    scale = sum(u**2*sum(map(abs,row)) for u,row in zip(norms,r))
    check(scale*512*69*(1<<38)<1<<62,scale)


def conversions(rng):
    lib = s._native()
    check(lib,"Missing Stage 18 adapter")
    total = 0
    for w in range(1,514):
        k = 3*((8*w)//60+1)
        ow = (2*k+1)*20//8
        end = 1<<(8*w-1)
        check(512*end**2 < 1<<(8*ow-1),w)
        vals = [-end,end-1,0,1,-1]+[rng.randrange(-end,end) for _ in range(14)]
        n = len(vals)
        snap = s.Snapshot([vals],n,1,w,s.prev.old._native())
        out = (c.c_int32*(k*n))()
        check(lib.convert18(snap.items,0,n,n,k,out,(c.c_int32*(16*k))()),w)
        for i,value in enumerate(vals):
            digits = out[i::n]
            check(min(digits)>=-(1<<19) and max(digits)<1<<19,w)
            check(sum(d<<(20*h) for h,d in enumerate(digits))==value,(w,i))
        total += n
    return total


def verify(p,rows,x,y,route):
    # Repeated rows allow independent, cheap Python references at maximum width.
    expected = []
    for v in (x,y):
        part = [sum(a*b for a,b in zip(row,v)) for row in rows]
        expected.append([part[i%len(part)] for i in range(p.n)])
    result = p(x,y)
    check(result==tuple(expected),(p.n,p.bits,p.last))
    check(p.last.startswith(route),(p.n,p.last,route))
    return 2*p.n


def dense(n,bits,workers):
    w = (bits+8)//8
    end = 1<<(8*w-1)
    hard = sum(-(1<<19)<<(20*i) for i in range((8*w-1)//20))
    rows = [[q]*n for q in (-end,end-1,hard)]
    rows.append([(-end if i%2 else end-1) for i in range(n)])
    matrix = [rows[i%4][:] for i in range(n)]
    _,p = s.prepare(matrix,bits,3,workers,toom=True)
    matrix[0][0] = 0
    zero = [0]*n
    mixed = [hard if i%16==0 else -17 for i in range(n)]
    try:
        count = verify(p,rows,rows[0],rows[2],"T")
        count += verify(p,rows,mixed,mixed[::-1],"L")
        count += verify(p,rows,zero,zero,"L")
        count += verify(p,rows,rows[3],rows[1],"T")
        rejects(OverflowError,p,[end]+zero[1:],zero)
        rejects(OverflowError,p,zero,[-end-1]+zero[1:])
        rejects(TypeError,p,[True]+zero[1:],zero)
        rejects(ValueError,p,zero[:-1],zero)
    finally:
        p.close()
    rejects(RuntimeError,p,zero,zero)
    return count


def compact(rng):
    total = 0
    for n,bits,workers in [(64,1024,1),(127,1536,4),(160,1536,4)]:
        def row(step):
            a = [rng.getrandbits(bits if i%step==0 else 32)*rng.choice([-1,1]) for i in range(n)]
            rng.shuffle(a)
            return a
        for a,b,route in [(16,1,"L"),(1,16,"L"),(4,4,"S"),(2,2,"L"),(16,16,"S")]:
            rows = [row(a) for _ in range(n)]
            _,p = s.prepare(rows,bits,3,workers)
            try:
                total += verify(p,rows,row(b),row(b),route)
                total += verify(p,rows,[0]*n,[0]*n,"S" if a>=4 else "L")
            finally:
                p.close()
    rows = [[1]*64]*64
    for allow in (True,False):
        with patch.object(s,"_native",return_value=None) if allow else patch.object(
                s.prev.old,"_limbs",side_effect=AssertionError):
            _,p = s.prepare(rows,1024,3,4,allow)
            try:
                total += verify(p,rows,rows[0],rows[1],"S" if allow else "V")
            finally:
                p.close()
    rows = [[1<<3071]*192]*192
    _,p = s.prepare(rows,3072,3,4,False)
    try:
        total += verify(p,rows[:1],rows[0],rows[1],"D")
        check(p.toom is None,"unexpected Toom workspace")
    finally:
        p.close()
    return total


if __name__=="__main__":
    rng = Random(18009)
    proof()
    checked = conversions(rng)
    count = compact(rng)
    for shape in [(192,3072,1),(257,4096,4),(512,4096,4)]:
        count += dense(*shape)
    print("PASS",checked,"digit conversions,",count,"scalar outputs")
