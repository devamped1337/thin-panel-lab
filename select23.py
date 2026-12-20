"""Opt-in Stage 23 deep splits. Keep calls on a plan serial."""
import ctypes as c
from functools import lru_cache
from math import lcm
import mmap

import select19
import select20
import select22
from select16 import N,P,Q,exact13,select13
from build23 import dll

BASE = ((0,1),(1,0),(1,1),(-1,1),(2,1),(-2,1),(1,2),(-1,2))
POINTS = {
    7: BASE+((-3,1),(-1,3),(2,3),(-2,3),(-4,1)),
    8: BASE+((3,1),(-3,1),(1,3),(-1,3),(-3,2),(-2,3),(-4,1)),
}


def interpolate(points):
    """Homogeneous Lagrange polynomials with one positive common denominator."""
    numerators,denominators = [],[]
    for x,y in points:
        coeff,den = [1],1
        for a,b in points:
            if (x,y)==(a,b):
                continue
            den *= x*b-y*a
            coeff = [b*v-a*u for v,u in zip([0]+coeff,coeff+[0])]
        numerators.append(coeff)
        denominators.append(den)
    scale = lcm(*denominators)
    return scale,[[x*(scale//den) for x in row] for row,den in zip(numerators,denominators)]


@lru_cache(None)
def tables(d):
    pts = POINTS[d]
    weights = [x**j*y**(d-1-j) for x,y in pts for j in range(d)]
    scale,rows = interpolate(pts)
    flat = sum(rows,[])
    if d==8:
        # Move the high weight to the next base-2^23 digit.
        high = [(v+(1<<22))>>23 for v in flat]
        flat = [v-(h<<23) for v,h in zip(flat,high)]+high
    if max(map(abs,weights))>16384 or max(map(abs,flat))>58879497600:
        raise ArithmeticError("Invalid evaluation or inverse weights")
    return (N*len(weights))(*weights),(c.c_int64*len(flat))(*flat),scale


@lru_cache(None)
def _native():
    if not dll.is_file() or not select19._native():
        return None
    lib = c.CDLL(str(dll))
    lib.prepare23.argtypes = (P,N,N,N,N,N,N,P,P,P)
    lib.panel23.argtypes = (P,N,N,N,N,P,P,P)
    lib.rows23.argtypes = (P,P,P,N,N,N,N,N,N,P,P,P,P,P)
    return lib


class Dense(select19.Adaptive):
    """Insert this backend after Stage 20 has tried residual reduction."""

    def _apply_dense(self,v):
        if self.n<192 or self.bits<3072:
            return super()._apply_dense(v)
        lib = _native()
        n,w,d = self.n,self.width,self.split
        t = 8*w//(23*d)+1
        k,l = d*t,t+1
        skip = k-(8*w//23+1)
        stride = 2*k+4
        ow = stride*23//8
        weights,inverse,scale = tables(d)
        if self.toom is None:
            gemm = exact13.prev.mkl()[0]
            count = n*n*(3*((2*d-1)*t-skip)+4*d-12)
            a = (c.c_ubyte*count).from_buffer(mmap.mmap(-1,count))
            def build(lo,hi,matrix=self.matrix):
                if not lib.prepare23(matrix.items,lo*n,hi*n,n*n,8*w-1,d,t,weights,a,
                                     (N*(272*k+512))()):
                    raise ArithmeticError("Matrix conversion")
            self._run(build)
            self.toom = a,gemm,self.workers,d
        a,gemm,workers,split = self.toom
        if workers!=self.workers or split!=d:
            raise RuntimeError("Cannot repartition a packed matrix")
        b = (c.c_double*(2*n*l*(2*d-1)))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        if not lib.panel23(raw,n,w,d,t,weights,b,(c.c_double*k)()):
            raise ArithmeticError("Panel conversion")
        def run(lo,hi):
            m = hi-lo
            if not lib.rows23(gemm,a,b,n,lo,m,d,t,skip,inverse,(c.c_double*(m*n))(),
                              (c.c_double*(2*l*m))(),(Q*((2*stride+4*l)*m))(),out):
                raise ArithmeticError("Invalid carry")
        self._run(run)
        result = exact13._result(out,ow,n)
        for col in result:
            for i,num in enumerate(col):
                col[i],rem = divmod(num,scale)
                if rem:
                    raise ArithmeticError("Non-integral interpolation")
        self.last = f"P{d}x23-{self.workers}"
        return result


class Adaptive(select20.Adaptive,Dense):
    """Reuse Stage 20 dispatch and close() for the shared plan state."""


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True,*,split):
    """Explicit experimental split only. Use select22 for ordinary plans."""
    if type(split)!=int or split not in POINTS:
        raise ValueError("Expected split 7 or 8")
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    # Preserve Stage 22's single-use fallback.
    if uses==1 or not _native():
        return select22.prepare(matrix,bits,uses,max_workers,allow_gmp)
    plan = Adaptive(matrix,bits,max_workers,choice,allow_gmp,select19.scanner())
    plan.split = split
    return "adaptive",plan
