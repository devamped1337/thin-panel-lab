"""Opt-in Windows x64 integer plans. Build Stage 11 and Stage 12 first."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path
from build12 import dll
from exact11 import mkl, _pack

lib = c.CDLL(str(dll))
P,N = c.c_void_p,c.c_int
for name,args in {
    "matrix12":(P,N,N,N,N,P,P),
    "panel12":(P,N,N,N,N,N,P,P),
    "rows12":(P,P,P,N,N,N,N,N,N,P,P,P,P),
    "read12":(P,P,P,N,N),
    "clear12":(P,P,N),
    "gmp12":(P,P,P,P,N,N,N,N),
}.items():
    f = getattr(lib,name)
    f.argtypes,f.restype = args,None


@lru_cache(None)
def gmp():
    path = Path(os.environ.get("PANEL_GMP",r"C:\Program Files\Git\ucrt64\bin\libgmp-10.dll"))
    if not path.is_absolute():
        raise ValueError("Specify an absolute native Windows GMP path")
    with os.add_dll_directory(str(path.parent)):
        d = c.CDLL(str(path))
    if c.c_int.in_dll(d,"__gmp_bits_per_limb").value!=64:
        raise ValueError("Expected 64-bit limbs")
    names = "init clear import export neg set_ui addmul".split()
    ops = (P*7)(*(c.cast(getattr(d,"__gmpz_"+s),P) for s in names))
    return ops,d,c.c_char_p.in_dll(d,"__gmp_version").value.decode()


def layout(n,bits,depth):
    if (type(n)!=int or not 1<=n<=512 or type(bits)!=int or not 1<=bits<=4096
            or type(depth)!=int or depth not in (1,2)):
        raise ValueError("Expected side 1..512, magnitude bits 1..4096 and depth 1 or 2")
    blocks = 1<<depth
    width = (bits+8)//8
    for r in range(25,15,-1):
        t = (8*width)//(r*blocks)+1
        if n*t*(1<<(2*(r+depth-1)))<=1<<53:
            return width,t,r
    raise ArithmeticError("No safe layout")


def _result(out,ow,n):
    b = out.raw
    v = [int.from_bytes(b[i:i+ow],"little",signed=True) for i in range(0,len(b),ow)]
    return v[:n],v[n:]


def _matrix(a,n,w):
    raw = b"".join(_pack(row,n,w) for row in a)
    if len(raw)!=n*n*w:
        raise ValueError("Wrong matrix size")
    return raw


class GMP:
    def __init__(self,matrix,bits,workers=1):
        if type(workers)!=int or not 1<=workers<=8:
            raise ValueError("Expected 1..8 workers")
        n = self.n = len(matrix)
        width = self.width = layout(n,bits,1)[0]
        self.padded = (width+7)//8*8
        self.ops,self.dep,self.version = gmp()
        # Check the same signed byte domain as the digit kernels.
        raw = _matrix(matrix,n,width)
        self.clear = lib.clear12
        ptrs = (c.c_uint64*(2*n*n))()
        lib.read12(self.ops,ptrs,raw,n*n,width)
        self.ptrs = ptrs
        self.workers = min(workers,n)
        self.pool = ThreadPoolExecutor(self.workers) if self.workers>1 else None

    def close(self):
        if self.pool:
            self.pool.shutdown()

    def __call__(self,x,y):
        n,w = self.n,self.width
        raw = _pack(x,n,w)+_pack(y,n,w)
        ow = 2*self.padded+8
        out = c.create_string_buffer(2*n*ow)
        v = (c.c_uint64*(4*n))()
        lib.read12(self.ops,v,raw,2*n,w)
        def run(i):
            lib.gmp12(self.ops,self.ptrs,v,out,n,i*n//self.workers,(i+1)*n//self.workers,ow)
        try:
            if self.pool:
                jobs = []
                try:
                    for i in range(self.workers):
                        jobs.append(self.pool.submit(run,i))
                finally:
                    from concurrent.futures import wait
                    wait(jobs)
                for job in jobs:
                    job.result()
            else:
                run(0)
        finally:
            lib.clear12(self.ops,v,2*n)
        return _result(out,ow,n)

    def __del__(self):
        if hasattr(self,"ptrs"):
            self.clear(self.ops,self.ptrs,self.n*self.n)


def prepare(matrix,bits,depth=2,workers=1):
    n = len(matrix)
    w,t,r = layout(n,bits,depth)
    if type(workers)!=int or not 1<=workers<=8:
        raise ValueError("Expected 1..8 workers")
    blocks = 1<<depth
    k = t*blocks
    ow = (2*k+1)*r//8
    gemm = mkl()[0]
    a = (c.c_int32*(k*n*n))()
    lib.matrix12(_matrix(matrix,n,w),n,w,k,r,a,(c.c_double*(16*k))())
    workers = min(workers,n)
    pool = ThreadPoolExecutor(workers) if workers>1 else None
    def apply(x,y):
        b = (c.c_double*(2*n*t*3**depth))()
        out = c.create_string_buffer(2*n*ow)
        lib.panel12(_pack(x,n,w)+_pack(y,n,w),n,w,t,r,blocks,b,(c.c_double*k)())
        def run(i):
            start = i*n//workers
            rows = (i+1)*n//workers-start
            lib.rows12(gemm,a,b,n,start,rows,t,r,blocks,(c.c_double*(rows*n))(),
                       (c.c_double*(4*t*rows))(),(c.c_int64*(4*k*rows))(),out)
        if pool:
            list(pool.map(run,range(workers)))
        else:
            run(0)
        return _result(out,ow,n)
    apply.close = pool.shutdown if pool else lambda:None
    apply.matrix_bytes = c.sizeof(a)
    return apply
