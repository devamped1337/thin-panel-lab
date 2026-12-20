"""Verify the physical cache independently, then exercise real plan calls."""
import ctypes as c
from importlib import import_module
from random import Random
from unittest.mock import patch

import select22 as s
from select16 import Snapshot

old = import_module("stage21-test")
check,verify,rejects = old.check,old.verify,old.rejects
B,H = old.B,old.H


def read_digit(buf,base,i,m):
    # Invert the stripe layout by byte position, independently of C shifts.
    if i>=m-m%32:
        start = base+3*i
        return int.from_bytes(buf[start:start+3],"little",signed=True)
    group,lane,slot = i//32,i%8,i%32//8
    pos = base+96*group+4*lane
    data = bytes(buf[pos+32*(h//4)+h%4] for h in range(3*slot,3*slot+3))
    return int.from_bytes(data,"little",signed=True)


def cache(rng):
    lib = s._native()
    weights = s.tables()[0]
    total = 0
    max_carry = 0
    for w in range(385,514):
        t = 8*w//138+1
        end = 1<<(8*w-1)
        hard = sum(-H<<(23*i) for i in range((8*w-1)//23))
        vals = [-end,end-1,hard,-hard,0,-1,1,H,-H,H-1,-H-1]
        m = (32,64,256,512)[(w//32)%4]+w%32
        vals.extend(rng.randrange(-end,end) for _ in range(m-len(vals)))
        # Offset writes simulate an unaligned worker slice with guards.
        start = 3
        row = [1]*start+vals+[2,3]
        snap = Snapshot([row],len(row),1,w,s.select19.scanner())
        size = 33*t+12
        raw = (c.c_ubyte*(len(row)*size))()
        c.memset(raw,165,c.sizeof(raw))
        check(lib.prepare22(snap.items,start,start+m,len(row),8*w-1,6,t,weights,raw,
                            (s.N*(272*6*t+512))()),w)
        data = bytes(raw)
        check(data[:start*size]==b"\xa5"*(start*size) and
              data[(start+m)*size:]==b"\xa5"*(2*size),"guard overwrite")
        buf = data[start*size:(start+m)*size]
        tail = 33*t*m
        for i in sorted(set(range(32))|set(range(m-32,m))|{j for j in (255,256) if j<m}):
            chunks = old.blocks(vals[i],t)
            for p in range(11):
                expect = sum(u*v for u,v in zip(chunks,weights[p*6:p*6+6]))
                digits = [read_digit(buf,3*(p*t+j)*m,i,m) for j in range(t)]
                check(min(digits)>=-H and max(digits)<H,(w,i,p,"range"))
                if p<2:
                    carry = 0
                elif p<8:
                    index = tail+(p-2)*m+i
                    carry = int.from_bytes(buf[index:index+1],"little",signed=True)
                    check(abs(carry)<=32,"short carry")
                else:
                    index = tail+6*m+2*((p-8)*m+i)
                    carry = int.from_bytes(buf[index:index+2],"little",signed=True)
                    check(abs(carry)<=182,"long carry")
                max_carry = max(max_carry,abs(carry))
                value = sum(v<<(23*j) for j,v in enumerate(digits+[carry]))
                check(value==expect,(w,i,p,"reconstruction"))
                total += 1
    check(max_carry>127,"missing wide carry")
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
        count = verify(p,rows,x,rows[3],"P6x23-")
        cached = p.toom
        check(c.sizeof(cached[0])==n*n*(33*(8*w//138+1)+12),"mapped bytes")
        count += verify(p,rows,y,y[::-1],"R-V")
        count += verify(p,rows,rows[1],rows[2],"constant")
        count += verify(p,rows,rows[-2],rows[-1],"P6x23-")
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
            total += verify(p,[row],row,row,"T6x23-")
        finally:
            p.close()
    return total


if __name__=="__main__":
    check(s._native(),"Build Stage 22 first")
    rng = Random(221117)
    old.identities()
    digits = cache(rng)
    total = controls(rng)
    for args in ((192,3072,1),(257,3584,4),(512,4096,4)):
        total += dense(*args,rng)
    print("PASS",digits,"cached evaluations,",total,"scalar outputs")
