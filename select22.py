"""Opt-in Stage 22 dense cache. Keep calls on a plan serial."""
import ctypes as c
from functools import lru_cache
import mmap

import select19
import select20
import select21
from select16 import N,P,Q,exact13,select13
from select21 import tables
from build22 import dll


@lru_cache(None)
def _native():
    if not dll.is_file() or not select19._native():
        return None
    lib = c.CDLL(str(dll))
    lib.prepare22.argtypes = (P,N,N,N,N,N,N,P,P,P)
    lib.panel21.argtypes = (P,N,N,N,N,P,P,P)
    lib.rows22.argtypes = (P,P,P,N,N,N,N,N,P,P,P,P,P)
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
            count = n*n*(33*t+12)
            a = (c.c_ubyte*count).from_buffer(mmap.mmap(-1,count))
            def build(lo,hi,matrix=self.matrix):
                if not lib.prepare22(matrix.items,lo*n,hi*n,n*n,8*w-1,d,t,weights,a,
                                     (N*(272*k+512))()):
                    raise ArithmeticError("Matrix conversion")
            self._run(build)
            self.toom = a,gemm,self.workers
        a,gemm,workers = self.toom
        if workers!=self.workers:
            raise RuntimeError("Cannot repartition a packed matrix")
        b = (c.c_double*(2*n*l*(2*d-1)))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        if not lib.panel21(raw,n,w,d,t,weights,b,(c.c_double*k)()):
            raise ArithmeticError("Panel conversion")
        def run(lo,hi):
            m = hi-lo
            if not lib.rows22(gemm,a,b,n,lo,m,d,t,inverse,(c.c_double*(m*n))(),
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


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    # Materialising eleven points costs more on the first call.
    if uses==1 or not _native():
        return select21.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,select19.scanner())
