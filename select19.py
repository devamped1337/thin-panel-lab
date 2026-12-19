"""Opt-in Stage 19 dense Toom-3. Keep calls on one plan serial."""
import ctypes as c
from functools import lru_cache
import mmap

import select18 as prev
from select16 import N,P,Q,exact13,select13,_native as scanner
from build19 import dll


@lru_cache(None)
def _native():
    if not dll.is_file() or not prev._native():
        return None
    lib = c.CDLL(str(dll))
    for name,args in (
        ("convert19",(P,N,N,N,N,P,P)),
        ("cuts19",(P,N,N,P)),
        ("rows19",(P,P,P,N,N,N,N,P,P,P,P,P)),
    ):
        f = getattr(lib,name)
        f.argtypes,f.restype = args,N
    return lib


class Adaptive(prev.Adaptive):
    def _apply_dense(self,v):
        if self.n<192 or self.bits<3072:
            return super()._apply_dense(v)
        n,w = self.n,self.width
        t = (8*w)//66+1
        k = 3*t
        ow = (2*k+1)*22//8
        lib = _native()
        if self.toom is None:
            gemm = exact13.prev.mkl()[0]
            # The exported buffer holds the anonymous mapping alive. Workers
            # write every digit, avoiding a separate Python-side zero fill.
            a = (c.c_int32*(n*n*k)).from_buffer(mmap.mmap(-1,4*n*n*k))
            def build(lo,hi,matrix=self.matrix):
                if not lib.convert19(matrix.items,lo*n,hi*n,n*n,k,a,(c.c_int32*(16*k))()):
                    raise ArithmeticError("Unconsumed digit or carry")
            self._run(build)
            self.toom = a,gemm
        a,gemm = self.toom
        b = (c.c_double*(10*n*t))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        prev._native().panel3(raw,n,w,t,22,b,(c.c_double*k)())
        cuts = (N*80)()
        if not lib.cuts19(b,n,t,cuts):
            raise ArithmeticError("Unsafe panel partition")
        def run(lo,hi):
            m = hi-lo
            if not lib.rows19(gemm,a,b,n,lo,m,t,cuts,(c.c_double*(m*n))(),
                              (c.c_double*(2*t*m))(),(Q*(16*t*m))(),out):
                raise ArithmeticError("Invalid layout or inexact interpolation")
        self._run(run)
        self.last = "T22-"+str(self.workers)
        return exact13._result(out,ow,n)


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    if not _native():
        return prev.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,scanner())
