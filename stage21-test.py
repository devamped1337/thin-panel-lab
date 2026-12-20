"""Independent polynomial, digit, carry, dispatch and end-to-end checks."""
import ctypes as c
from importlib import import_module
from random import Random
from unittest.mock import patch

import select21 as s
from select16 import Snapshot

old = import_module("stage18-test")
check,verify,rejects = old.check,old.verify,old.rejects
B = 1<<23
H = B//2


def identities():
    weights,inverse,scale = s.tables()
    for i in range(6):
        for j in range(6):
            for h in range(11):
                v = sum(weights[6*p+i]*weights[6*p+j]*inverse[11*p+h] for p in range(11))
                check(v==scale*(i+j==h),(i,j,h))
    norm = max(sum(map(abs,weights[p*6:p*6+6])) for p in range(11))
    check(norm==364 and norm*H+364+H < 1<<31,"evaluation bound")
    check(31*512*H**2 + (1<<36)<1<<59,"convolution bound")
    check(sum(map(abs,inverse))*H < 1<<55,"interpolation bound")
    for w in range(385,514):
        t = 8*w//138+1
        ow = (12*t+4)*23//8
        check(23<=t<=30 and 138*t>=8*w+2,w)
        check(scale*512*(1<<(8*w-1))**2 < 1<<(8*ow-1),w)


def blocks(x,t):
    chunks = []
    for _ in range(6):
        value = 0
        for j in range(t):
            x,r = divmod(x+H,B)
            value += (r-H)<<(23*j)
        chunks.append(value)
    check(x==0,"unconsumed high bits")
    return chunks


def conversions(rng):
    lib = s._native()
    weights = s.tables()[0]
    total = 0
    for w in range(385,514):
        end = 1<<(8*w-1)
        t = 8*w//138+1
        l = t+1
        vals = [-end,end-1,-1,0,1,H,-H,H-1,-H-1]+[rng.randrange(-end,end) for _ in range(10)]
        n = 193
        rows = [[vals[i%len(vals)] for i in range(n)], [vals[-1-i%len(vals)] for i in range(n)]]
        snap = Snapshot(rows,n,2,w,s.select19.scanner())
        a = (s.N*(11*l*2*n))()
        b = (c.c_double*(11*l*2*n))()
        check(lib.prepare21(snap.items,0,2*n,2*n,8*w-1,6,t,weights,a,
                            (s.N*(272*6*t+256))()),w)
        raw = b"".join(s.exact13._pack(z,n,w) for z in rows)
        check(lib.panel21(raw,n,w,6,t,weights,b,(c.c_double*(6*t))()),w)
        for q,row in enumerate(rows):
            for i in (list(range(len(vals)))+[n-1]):
                chunks = blocks(row[i],t)
                for p in range(11):
                    expect = sum(u*v for u,v in zip(chunks,weights[6*p:6*p+6]))
                    start = p*l*2*n+q*n+i
                    digits = a[start:start+l*2*n:2*n]
                    off = (p*n+i)*2*l+q
                    check(digits==b[off:off+2*l:2],(w,i,p,"panel"))
                    check(min(digits)>=-H and max(digits)<H,(w,i,p,"range"))
                    check(sum(v<<(23*j) for j,v in enumerate(digits))==expect,(w,i,p))
                    total += 1
    return total


def dense(n,bits,workers,rng):
    w = (bits+8)//8
    end = 1<<(8*w-1)
    hard = sum(-H<<(23*i) for i in range((8*w-1)//23))
    rows = [[hard]*n,[-end]*n,[end-1]*n,[-end if i%2 else end-1 for i in range(n)]]
    rows.extend([rng.randrange(-end,end) for _ in range(n)] for _ in range(3))
    a = [rows[i%len(rows)][:] for i in range(n)]
    _,p = s.prepare(a,bits,3,workers,False)
    a[0][0] = 0
    # At n=512 the zero-point low digits force a dot of exactly 2^53.
    x = [hard+(rng.getrandbits(1400)<<23) for _ in range(n)]
    check(all(v%B==H for v in x) and hard%B==H,"boundary")
    y = [end-1-rng.getrandbits(100) for _ in range(n)]
    try:
        count = verify(p,rows,x,rows[3],"T6x23-")
        cached = p.toom
        count += verify(p,rows,y,y[::-1],"R-V")
        count += verify(p,rows,rows[1],rows[2],"constant")
        count += verify(p,rows,rows[-2],rows[-1],"T6x23-")
        check(p.toom is cached and cached is not None,"cache changed")
        rejects(OverflowError,p,[end]+x[1:],y)
        rejects(OverflowError,p,x,[-end-1]+y[1:])
        rejects(TypeError,p,[True]+x[1:],y)
        rejects(ValueError,p,x,y[:-1])
    finally:
        p.close()
    check(p.toom is None and p.row_sums is None and p.packed is None,"retained state")
    rejects(RuntimeError,p,x,y)
    return count


def controls(rng):
    total = 0
    for n,bits in ((191,3072),(192,3071)):
        row = [1<<(bits-1)]*n
        _,p = s.prepare([row]*n,bits,3,4,False)
        try:
            total += verify(p,[row],row,row,"D")
        finally:
            p.close()
    row = [rng.getrandbits(3072) for _ in range(192)]
    _,p = s.prepare([row]*192,3072,uses=1,allow_gmp=False)
    try:
        total += verify(p,[row],row,row,"T22-")
    finally:
        p.close()
    with patch.object(s,"_native",return_value=None):
        row = [rng.getrandbits(3072) for _ in range(192)]
        _,p = s.prepare([row]*192,3072,3,4,False)
        try:
            total += verify(p,[row],row,row,"T22-")
        finally:
            p.close()
    return total


if __name__=="__main__":
    check(s._native(),"Build Stage 21 first")
    rng = Random(211117)
    identities()
    digits = conversions(rng)
    total = controls(rng)
    for args in ((192,3072,1),(257,3584,4),(512,4096,4)):
        total += dense(*args,rng)
    print("PASS",digits,"point evaluations,",total,"scalar outputs")
