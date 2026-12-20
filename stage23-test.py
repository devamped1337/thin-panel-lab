"""Stage 23 numeric certificate, independent packed decoding and plan tests."""
import ctypes as c
from importlib import import_module
from random import Random
from unittest.mock import patch

import select23 as s
from select16 import Snapshot

old = import_module("stage22-test")
check,verify,rejects = old.check,old.verify,old.rejects
B,H = old.B,old.H


def certificate(d):
    weights,inv,scale = s.tables(d)
    m = 2*d-1
    def full(i):
        return inv[i]+(B*inv[i+m*m] if d==8 else 0)
    # For all pairs of basis monomials, test every recovered coefficient.
    for i in range(d):
        for j in range(d):
            for h in range(m):
                r = sum(weights[p*d+i]*weights[p*d+j]*full(p*m+h) for p in range(m))
                check(r==scale*(i+j==h),(d,i,j,h))
    for p in range(m):
        row = weights[p*d:p*d+d]
        lower = upper = 0
        for _ in range(26):
            lo = sum(min(-H*w,(H-1)*w) for w in row)+lower
            hi = sum(max(-H*w,(H-1)*w) for w in row)+upper
            bound = 31 if p<8 else 63
            check(-(1<<bound)<=lo<=hi+H<1<<bound,(d,p,"evaluation"))
            check((lo+H)//B<=lower<=upper<=(hi+H)//B,"nested carry intervals")
            lower,upper = (lo+H)//B,(hi+H)//B
            # Interim carries live in int32 / double. Only the last one is packed.
            check(-32768<=lower<=upper<32768,(d,p,"intermediate",lower,upper))
            if p<2:
                check(lower==upper==0,"endpoint")
        if 2<=p<8:
            # At d=8, p=5, independent full digits allow a +128 carry.
            # Bound the actual top digit for each signed input width.
            # All lower digits together have magnitude < one top-digit unit.
            for w in range(385,514):
                t = 8*w//(23*d)+1
                unit = B**(d*t-1)
                top = min(H,(1<<(8*w-1))//unit+1)
                ranges = [(-H,H-1)]*(d-1)+[(-top,min(top,H-1))]
                lo = sum(min(a*z,b*z) for (a,b),z in zip(ranges,row))+lower
                hi = sum(max(a*z,b*z) for (a,b),z in zip(ranges,row))+upper
                check(-128<=(lo+H)//B<=(hi+H)//B<128,(d,p,w,"packed carry"))
    check(27*512*H**2+(1<<36)<1<<59,"band")
    # Each point contributes at most 2*t+3 normalised digits including
    # the carry. The optional high weight extends the span by one.
    sums = [sum(sum(abs(inv[part*m*m+p*m+h]) for part in range(len(inv)//(m*m)))
                for p in range(m)) for h in range(m)]
    worst = max(sum(sums[i:i+3]) for i in range(m-2))*H
    check(worst+(1<<40)<1<<60,(d,"interpolation"))
    for w in range(385,514):
        t = 8*w//(23*d)+1
        k = d*t
        skip = k-(8*w//23+1)
        check(0<=skip<d and 2*t+4<=3*t and (k-skip)*23>8*w,"trim")
        ow = (2*k+4)*23//8
        check(scale*512*(1<<(8*w-1))**2 < 1<<(8*ow-1),"output")
    return worst


def blocks(x,t,d):
    result = []
    for _ in range(d):
        z = 0
        for j in range(t):
            x,r = divmod(x+H,B)
            z += (r-H)<<(23*j)
        result.append(z)
    check(x==0,"high bits")
    return result


def cache(d,rng):
    lib = s._native()
    weights = s.tables(d)[0]
    points = 2*d-1
    total = 0
    for w in range(385,514):
        t = 8*w//(23*d)+1
        k = d*t
        skip = k-(8*w//23+1)
        planes = points*t-skip
        end = 1<<(8*w-1)
        hard = sum(-H<<(23*i) for i in range((8*w-1)//23))
        vals = [-end,end-1,hard,-hard,0,-1,1,H,-H,H-1,-H-1]
        if d==8:
            # Two successive extreme columns at -2 produce carries 127, 128.
            # Force both through the actual matrix encoder and panel below.
            col = [H-1 if h%2==0 else -H for h in range(d)]
            v = sum(x*y for x,y in zip(col,weights[5*d:6*d]))
            check((v+H)//B==127 and (v+127+H)//B==128,"carry probe")
            probe = (1+B)*sum(x<<(23*t*h) for h,x in enumerate(col))
            check(-end<=probe<end,"probe width")
            vals.append(probe)
        m = 256+w%32
        vals.extend(rng.randrange(-end,end) for _ in range(m-len(vals)))
        start = 3
        row = [1]*start+vals+[2,3]
        snap = Snapshot([row],len(row),1,w,s.select19.scanner())
        size = 3*planes+4*d-12
        raw = (c.c_ubyte*(len(row)*size))()
        c.memset(raw,165,c.sizeof(raw))
        check(lib.prepare23(snap.items,start,start+m,len(row),8*w-1,d,t,weights,raw,
                            (s.N*(272*k+512))()),w)
        data = bytes(raw)
        check(data[:start*size]==b"\xa5"*(start*size) and
              data[(start+m)*size:]==b"\xa5"*(2*size),"guard overwrite")
        buf = data[start*size:(start+m)*size]
        tail = 3*planes*m
        right = (c.c_double*(2*m*points*(t+1)))()
        panel = b"".join(s.exact13._pack(z,m,w) for z in (vals,vals[::-1]))
        check(lib.panel23(panel,m,w,d,t,weights,right,(c.c_double*k)()),"panel")
        for i in sorted(set(range(32))|set(range(m-32,m))|{255}):
            chunks = blocks(vals[i],t,d)
            for p in range(points):
                expect = sum(u*v for u,v in zip(chunks,weights[p*d:p*d+d]))
                first = p*t-(skip if p>=2 else 0)
                count = t-(skip if p==1 else 0)
                digits = [old.read_digit(buf,3*(first+j)*m,i,m) for j in range(count)]
                digits += [0]*(t-count)
                check(min(digits)>=-H and max(digits)<H,(w,i,p,"range"))
                if p<2:
                    carry = 0
                elif p<8:
                    index = tail+(p-2)*m+i
                    carry = int.from_bytes(buf[index:index+1],"little",signed=True)
                else:
                    index = tail+6*m+2*((p-8)*m+i)
                    carry = int.from_bytes(buf[index:index+2],"little",signed=True)
                digits.append(carry)
                check(sum(v<<(23*j) for j,v in enumerate(digits))==expect,(w,i,p,"value"))
                for q,r in ((0,i),(1,m-1-i)):
                    off = 2*(t+1)*(p*m+r)+q
                    check(digits==right[off:off+2*(t+1):2],(w,i,p,"right"))
                total += 1
    return total


def dense(n,bits,workers,rng,d):
    w = (bits+8)//8
    end = 1<<(8*w-1)
    hard = sum(-H<<(23*i) for i in range((8*w-1)//23))
    rows = [[hard]*n,[-end]*n,[end-1]*n,[-end if i%2 else end-1 for i in range(n)]]
    rows.extend([rng.randrange(-end,end) for _ in range(n)] for _ in range(3))
    a = [rows[i%len(rows)][:] for i in range(n)]
    _,p = s.prepare(a,bits,3,workers,False,split=d)
    a[0][0] = 0
    # At n=512 the zero-point low digits force a dot of exactly 2^53.
    x = [hard+(rng.getrandbits(1400)<<23) for _ in range(n)]
    check(all(v%B==H for v in x) and hard%B==H,"boundary")
    y = [end-1-rng.getrandbits(100) for _ in range(n)]
    try:
        count = verify(p,rows,x,rows[3],f"P{d}x23-")
        cached = p.toom
        t = 8*w//(d*23)+1
        planes = (2*d-1)*t-(d*t-8*w//23-1)
        check(c.sizeof(cached[0])==n*n*(3*planes+4*d-12),"mapped bytes")
        count += verify(p,rows,y,y[::-1],"R-V")
        count += verify(p,rows,rows[1],rows[2],"constant")
        count += verify(p,rows,rows[-2],rows[-1],f"P{d}x23-")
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
        _,p = s.prepare([row]*n,bits,3,4,False,split=7)
        try:
            total += verify(p,[row],row,row,"D")
        finally:
            p.close()
    row = [rng.getrandbits(3072) for _ in range(192)]
    _,p = s.prepare([row]*192,3072,uses=1,allow_gmp=False,split=8)
    try:
        total += verify(p,[row],row,row,"T22-")
    finally:
        p.close()
    with patch.object(s,"_native",return_value=None):
        row = [rng.getrandbits(3072) for _ in range(192)]
        _,p = s.prepare([row]*192,3072,3,4,False,split=7)
        try:
            total += verify(p,[row],row,row,"P6x23-")
        finally:
            p.close()
    return total


if __name__=="__main__":
    check(s._native(),"Build Stage 23 first")
    rng = Random(231117)
    total = controls(rng)
    points = 0
    for d in (7,8):
        print("split",d,"numerator accumulator bound",certificate(d),flush=True)
        points += cache(d,rng)
        for args in ((192,3072,1),(257,3584,4),(512,4096,4)):
            total += dense(*args,rng,d)
    print("PASS",points,"point comparisons,",total,"scalar outputs")
