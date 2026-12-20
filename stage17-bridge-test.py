"""Independent comparisons for the Stage 17 selector and FLINT bridge."""
from random import Random
import ctypes as c
import flint17
import select17 as s


def check(plan,a,x,y):
    expected = tuple([sum(u*v for u,v in zip(row,z)) for row in a] for z in (x,y))
    if plan(x,y)!=expected:
        raise ArithmeticError((plan.last,len(a)))
    return 2*len(a)


def conversion():
    rng = Random(17018)
    lib = s._native()
    count = 0
    for size in [8,16,32,1048,1031,257]:
        end = 1<<(8*size-1)
        values = [-end,end-1,-1,0,1,-256,255,256]
        for bit in range(0,8*size-1,30):
            values.extend((1<<bit,-(1<<bit)))
        values.extend(rng.randrange(-end,end) for _ in range(64))
        raw = b"".join(v.to_bytes(size,"little",signed=True) for v in values)
        buf = c.create_string_buffer(raw,len(raw))
        n = len(values)//2
        for fn in (lib.newlong,None):
            a,b = [None]*n,[None]*n
            if not lib.unpack(c.pythonapi._PyLong_FromByteArray,c.pythonapi.PyList_SetItem,
                              fn,a,b,buf,n,size) or a+b!=values:
                raise ArithmeticError(("conversion",size))
            count += len(values)
    return count


def main():
    total = 0
    rng = Random(17017)
    for n,bits in [(1,7),(3,64),(65,1024),(128,4096),(512,1024)]:
        limit = 1<<(8*((bits+8)//8)-1)
        def vector():
            v = [rng.randrange(-min(1<<57,limit),min(1<<57,limit)) for _ in range(n)]
            for i in range(0,n,16):
                v[i] = rng.choice((-limit,limit-1,0))
            return v
        a = [vector() for _ in range(n)]
        if n>=64:
            a[0] = [(1<<58)-1]*n
            a[1] = [-(1<<58)]*n
            a[2] = [limit-1]*n
        for workers in (1,4):
            for plan in (s.prepare(a,bits,3,workers)[1],flint17.Native(a,bits,workers)):
                try:
                    for i in range(6):
                        x,y = vector(),vector()
                        if i==1:
                            x,y = [limit-1]*n,[-limit]*n
                        if i==2:
                            x=y=[0]*n
                        if i==3 and n>=64:
                            x,y = [(1<<58)-1]*n,[-(1<<58)+1]*n
                        total += check(plan,a,x,y)
                        if n>=64 and i==3 and plan.last[0] not in ("F","S"):
                            raise RuntimeError(plan.last)
                finally:
                    plan.close()
    print(total,"end-to-end scalar checks,",conversion(),"conversion checks")


if __name__=="__main__":
    main()
