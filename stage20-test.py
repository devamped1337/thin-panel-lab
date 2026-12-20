"""Stage 20 residual invariants, thresholds, fallback and end-to-end checks."""
from importlib import import_module
from random import Random
from unittest.mock import patch

import select20 as s

old = import_module("stage18-test")
check,verify,rejects = old.check,old.verify,old.rejects


def rules(rng):
    total = 0
    for width in range(385,514):
        capacity = ((width*8-8)+63)//64
        limit = 1<<(8*width-1)
        shift = 8*width-64*(capacity//8)
        for offset in (-limit,limit-1,0):
            direction = -1 if offset>0 else 1
            for step in (0,1,shift-1,shift,shift+1):
                values = [offset+direction*(rng.getrandbits(96)<<step) for _ in range(193)]
                result = s.reduce_column(values,capacity,width)
                check(result is not None,(width,step))
                c,d,z = result
                check([c+(v<<d) for v in z]==values,(width,step,c,d))
                check(all(-limit<=v<limit for v in z),width)
                limbs = sum((v.bit_length()+63)//64 for v in z)
                check(8*limbs<=capacity*len(z),limbs)
                check(5*(capacity+1)*limbs<=len(z)*capacity**2,"compact bound")
                total += len(z)
        bad = [limit-1]*192
        bad[1] = -limit
        check(s.reduce_column(bad,capacity,width) is None,"wide difference")
    # Exactly 192 * 48 / 8 limbs, then one more. Keep the nine probes zero.
    col = [0]*192
    slots = sorted(set(range(192))-{i*192//9 for i in range(9)})
    for i in slots[:144]:
        col[i] = (1<<511)+1
    check(s.reduce_column(col,48,385) is not None,"budget equality")
    col[slots[144]] = 1
    check(s.reduce_column(col,48,385) is None,"budget overflow")
    return total


def paths(n,bits,workers,allow,rng):
    end = 1<<(8*((bits+8)//8)-1)
    rows = [[-end]*n,[end-1]*n,[end-1 if i%2 else -end for i in range(n)]]
    rows.extend([rng.randrange(-end,end) for _ in range(n)] for _ in range(4))
    matrix = [rows[i%len(rows)][:] for i in range(n)]
    _,p = s.prepare(matrix,bits,8,workers,allow)
    matrix[0][0] = 0
    lo,hi = rows[:2]
    zero = [0]*n
    x = [-end+rng.getrandbits(130) for _ in range(n)]
    y = [end-1-rng.getrandbits(127) for _ in range(n)]
    stride = [rng.randrange(-(1<<159),1<<159)<<(bits-160) for _ in range(n)]
    compact = "L" if allow else "V"
    count = 0
    try:
        count += verify(p,rows,stride,stride[::-1],"R-"+compact)
        check(p.row_sums is None,"zero offsets should skip row sums")
        count += verify(p,rows,x,y,"R-"+compact)
        sums = p.row_sums
        check(sums[0]==-end*n,"snapshot")
        count += verify(p,rows,lo,hi,"constant")
        count += verify(p,rows,hi,zero,"constant")
        count += verify(p,rows,zero,zero,compact)
        count += verify(p,rows,lo,y,"R-"+compact)
        # One outlier cannot be represented after subtraction. No truncation.
        outlier = hi[:]
        outlier[1] = -end
        count += verify(p,rows,outlier,x,"T22-")
        count += verify(p,rows,x,rows[-1],"T22-")
        count += verify(p,rows,x,stride,"R-"+compact)
        check(p.row_sums is sums,"lost row sums")
        rejects(TypeError,p,[True]+x[1:],y)
        rejects(OverflowError,p,[end]+x[1:],y)
        rejects(OverflowError,p,x,[-end-1]+y[1:])
        rejects(ValueError,p,x,y[:-1])
    finally:
        p.close()
    check(p.row_sums is None and p.packed is None and p.toom is None,"pinned storage")
    rejects(RuntimeError,p,x,y)
    return count


def controls():
    count = 0
    for n,bits in ((191,3072),(192,3071)):
        row = [1<<(bits-1)]*n
        _,p = s.prepare([row]*n,bits,3,4,False)
        try:
            count += verify(p,[row],row,row,"D")
        finally:
            p.close()
    with patch.object(s.select19,"_native",return_value=None):
        row = [1<<3071]*192
        _,p = s.prepare([row]*192,3072,3,4,False)
        try:
            count += verify(p,[row],row,row,"D")
        finally:
            p.close()
    return count


if __name__=="__main__":
    check(s.select19._native(),"Build Stage 19 first")
    rng = Random(200485)
    values = rules(rng)
    total = controls()
    for args in ((192,3072,1,False),(257,3151,4,True),(512,4096,4,True)):
        total += paths(*args,rng)
    print("PASS",values,"reconstructed entries,",total,"scalar outputs")
