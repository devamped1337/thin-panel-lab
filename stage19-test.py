"""Stage 19 boundaries and end-to-end exactness. Run after build19.py."""
import ctypes as c
from contextlib import nullcontext
from importlib import import_module
from random import Random
from unittest.mock import patch

import select19 as s

old = import_module("stage18-test")
check,verify,rejects = old.check,old.verify,old.rejects


def conversion(rng):
    total = 0
    lib = s._native()
    check(lib,"Missing Stage 19 build")
    for w in range(1,514):
        end = 1<<(8*w-1)
        t = (8*w)//66+1
        k = 3*t
        ow = (2*k+1)*22//8
        check(k*22>=8*w+2 and 512*end**2 < 1<<(8*ow-1),w)
        check(6*512*k*(1<<42)<1<<62,w)
        values = [-end,end-1,0,1,-1]+[rng.randrange(-end,end) for _ in range(14)]
        # Boundaries where the 15-digit loop gives way to the tail.
        for pos in range(330,8*w-2,330):
            values.extend([(1<<pos)-1,-(1<<pos),(1<<pos)+1])
        n = len(values)
        snap = s.prev.Snapshot([values],n,1,w,s.scanner())
        out = (c.c_int32*(n*k))()
        check(lib.convert19(snap.items,0,n,n,k,out,(c.c_int32*(16*k))()),w)
        for i,value in enumerate(values):
            digits = out[i::n]
            check(min(digits)>=-(1<<21) and max(digits)<1<<21,w)
            check(sum(x<<(22*h) for h,x in enumerate(digits))==value,(w,i))
        total += n
    return total


def partitions(rng):
    checks = 0
    for n in (41,42,192,227,228,256,320,512):
        for t in (1,47,63):
            width = 2*t
            for randomize in (False,True):
                b = (c.c_double*(5*n*width))()
                cuts = (s.N*80)()
                norms = (1,1,3,3,7)
                for p,norm in enumerate(norms):
                    cap = norm<<21
                    for j in range(p*n*width,(p+1)*n*width):
                        b[j] = rng.randrange(-cap,cap) if randomize else -cap
                check(s._native().cuts19(b,n,t,cuts),(n,t))
                for p,norm in enumerate(norms):
                    endpoints = cuts[16*p:16*p+16]
                    ends = endpoints[:endpoints.index(n)+1]
                    check(ends[0]==0 and len(ends)<=14,ends)
                    if not randomize:
                        step = (1<<11)//norm**2
                        check(ends==list(range(0,n,step))+[n],ends)
                    for lo,hi in zip(ends,ends[1:]):
                        check(0<=lo<hi<=n,ends)
                        sums = [sum(abs(int(x)) for x in b[(p*n+lo)*width+h:(p*n+hi)*width:width])
                                for h in range(width)]
                        check(max(sums)*(norm<<21)<=1<<53,ends)
                        if hi<n:
                            check(max(v+abs(int(b[(p*n+hi)*width+h])) for h,v in enumerate(sums))
                                  *(norm<<21)>1<<53,ends)
                        checks += 1
    return checks


def dense(n,bits,workers,rng):
    w = (bits+8)//8
    end = 1<<(8*w-1)
    hard = sum(-(1<<21)<<(22*i) for i in range((8*w-1)//22))
    rows = [[q]*n for q in (-end,end-1,hard)]
    rows.append([(-end if i%2 else end-1) for i in range(n)])
    rows += [[rng.randrange(-end,end) for _ in range(n)] for _ in range(5)]
    matrix = [rows[i%len(rows)][:] for i in range(n)]
    _,p = s.prepare(matrix,bits,3,workers,allow_gmp=False)
    matrix[0][0] = 0
    zero = [0]*n
    try:
        count = verify(p,rows,rows[0],rows[2],"T22-")
        count += verify(p,rows,zero,zero,"V")
        count += verify(p,rows,rows[3],rows[1],"T22-")
        count += verify(p,rows,rows[6],rows[8],"T22-")
        rejects(OverflowError,p,[end]+zero[1:],zero)
        rejects(OverflowError,p,zero,[-end-1]+zero[1:])
        rejects(TypeError,p,[True]+zero[1:],zero)
        rejects(ValueError,p,zero[:-1],zero)
    finally:
        p.close()
    check(p.toom is None,"retained mapping")
    rejects(RuntimeError,p,zero,zero)
    return count


def fallback():
    total = 0
    for n,bits,missing in ((191,3072,False),(192,3071,False),(192,3072,True)):
        row = [1<<(bits-1)]*n
        with patch.object(s,"_native",return_value=None) if missing else nullcontext():
            _,p = s.prepare([row]*n,bits,3,4,False)
            try:
                total += verify(p,[row],row,row,"D")
                check(p.toom is None,"Unexpected Toom dispatch")
            finally:
                p.close()
    return total


if __name__=="__main__":
    rng = Random(190801)
    old.proof()
    digits = conversion(rng)
    checks = partitions(rng)
    total = fallback()
    for shape in ((192,3072,1),(257,3151,4),(512,4096,4)):
        total += dense(*shape,rng)
    print("PASS",digits,"conversions,",checks,"partitions,",total,"scalar results")
