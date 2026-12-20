"""Opt-in dense panel products with balanced Toom evaluation."""
import ctypes as c
from fractions import Fraction
from functools import lru_cache
from math import lcm
import mmap

import select19
import select20
from select16 import N,P,Q,exact13,select13
from build21 import dll


@lru_cache(None)
def tables():
    """Exact inverse of the homogeneous degree-ten evaluation matrix."""
    d = 6
    points = [(0,1),(1,0),(1,1),(-1,1),(2,1),(-2,1),(1,2),(-1,2),
              (3,1),(-3,1),(1,3)]
    def evals(degree):
        return [[x**j*y**(degree-j) for j in range(degree+1)] for x,y in points]
    m = len(points)
    rows = [[Fraction(x) for x in row]+[int(j==i) for j in range(m)]
            for i,row in enumerate(evals(m-1))]
    for j in range(m):
        i = next(i for i in range(j,m) if rows[i][j])
        rows[j],rows[i] = rows[i],rows[j]
        rows[j] = [v/rows[j][j] for v in rows[j]]
        for i in range(m):
            if i!=j:
                rows[i] = [x-rows[i][j]*v for x,v in zip(rows[i],rows[j])]
    coeff = [row[m+p] for p in range(m) for row in rows]
    scale = lcm(*(x.denominator for x in coeff))
    flat = [int(x*scale) for x in coeff]
    if scale!=1008000 or max(map(abs,flat))>52920000:
        raise ArithmeticError("Unexpected interpolation bounds")
    return (N*(d*m))(*sum(evals(d-1),[])),(N*(m*m))(*flat),scale


@lru_cache(None)
def _native():
    if not dll.is_file() or not select19._native():
        return None
    lib = c.CDLL(str(dll))
    lib.prepare21.argtypes = (P,N,N,N,N,N,N,P,P,P)
    lib.panel21.argtypes = (P,N,N,N,N,P,P,P)
    lib.rows21.argtypes = (P,P,P,N,N,N,N,N,P,P,P,P,P)
    return lib


class Dense(select19.Adaptive):
    """Insert this backend after Stage 20 has tried residual reduction."""

    def _apply_dense(self,v):
        if self.n<192 or self.bits<3072:
            return super()._apply_dense(v)
        lib = _native()
        n,w,d = self.n,self.width,6
        t = 8*w//(23*d)+1
        k,l = d*t,t+1
        stride = 2*k+4
        ow = stride*23//8
        weights,inverse,scale = tables()
        if self.toom is None:
            gemm = exact13.prev.mkl()[0]
            count = n*n*l*(2*d-1)
            a = (N*count).from_buffer(mmap.mmap(-1,4*count))
            def build(lo,hi,matrix=self.matrix):
                if not lib.prepare21(matrix.items,lo*n,hi*n,n*n,8*w-1,d,t,weights,a,
                                     (N*(272*k+256))()):
                    raise ArithmeticError("Matrix conversion")
            self._run(build)
            self.toom = a,gemm
        a,gemm = self.toom
        b = (c.c_double*(2*n*l*(2*d-1)))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        if not lib.panel21(raw,n,w,d,t,weights,b,(c.c_double*k)()):
            raise ArithmeticError("Panel conversion")
        def run(lo,hi):
            m = hi-lo
            if not lib.rows21(gemm,a,b,n,lo,m,d,t,inverse,(c.c_double*(m*n))(),
                              (c.c_double*(2*l*m))(),(Q*((2*stride+4*l)*m))(),out):
                raise ArithmeticError("Invalid carry")
        self._run(run)
        result = exact13._result(out,ow,n)
        for col in result:
            for i,num in enumerate(col):
                col[i],rem = divmod(num,scale)
                if rem:
                    raise ArithmeticError("Non-integral interpolation")
        self.last = f"T{d}x23-{self.workers}"
        return result


class Adaptive(select20.Adaptive,Dense):
    """Reuse Stage 20 dispatch and close() for the shared plan state."""


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    # Materialising eleven points costs more on the first call.
    if uses==1 or not _native():
        return select20.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,select19.scanner())
