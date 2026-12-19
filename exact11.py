"""Windows x64, CPython with OpenSSL 3. Use a fresh process for sequential MKL."""
import ctypes as c
import os
import _ssl
from pathlib import Path
from functools import lru_cache
from build11 import dll,root

lib = c.CDLL(str(dll))
P,N = c.c_void_p,c.c_int
lib.slices11.argtypes = (P,N,N,N,N,P,N,P)
lib.solve11.argtypes = (P,P,P,N,N,N,N,N,P,P,P)
lib.read11.argtypes = (P,P,P,N,N)
lib.free11.argtypes = (P,P,N)
lib.bn11.argtypes = (P,P,P,P,P,N,N,N)
lib.slices11.restype = lib.solve11.restype = lib.free11.restype = None
lib.read11.restype = lib.bn11.restype = N


@lru_cache(None)
def mkl():
    folder = root/"blas-deps"/"mkl"
    os.environ.update(MKL_NUM_THREADS="1",MKL_THREADING_LAYER="SEQUENTIAL",
                      MKL_INTERFACE_LAYER="LP64")
    search = os.add_dll_directory(str(folder))
    rt = c.CDLL(str(folder/"mkl_rt.3.dll"))
    if rt.MKL_Get_Max_Threads()!=1:
        raise RuntimeError("Use a fresh process with sequential oneMKL")
    return rt.cblas_dgemm,search,rt


@lru_cache(None)
def openssl():
    crypto = c.CDLL(str(Path(_ssl.__file__).parent/"libcrypto-3.dll"))
    names = "new free lebin2bn bn2lebinpad set_negative is_negative zero_ex mul add CTX_new CTX_free"
    ops = (P*11)(*(c.cast(getattr(crypto,"BN_"+x),P) for x in names.split()))
    return ops,crypto


def layout(n,bits,split):
    if type(n)!=int or not 1<=n<=512 or type(bits)!=int or not 1<=bits<=4096:
        raise ValueError("Expected side 1..512 and magnitude bits 1..4096")
    width = (bits+8)//8
    for r in range(25,15,-1):
        k = (8*width+r)//r
        if split:
            k += k%2
        t = k//2 if split else k
        bound = 1<<r if split else 1<<(r-1)
        if n*t*bound**2 <= 1<<53:
            return width,k,r
    raise ArithmeticError("No exact layout")


def _pack(row,n,width):
    raw = b"".join(int.to_bytes(x,width,"little",signed=True) for x in row)
    if len(raw)!=n*width:
        raise ValueError("Wrong length")
    return raw


class _BNMatrix:
    def __init__(self,raw,n,width):
        self.ops,self.crypto = openssl()
        self.free = lib.free11
        self.ptrs = (P*(n*n))()
        if not lib.read11(self.ops,self.ptrs,c.create_string_buffer(raw),n*n,width):
            raise MemoryError("BIGNUM conversion failed")

    def __del__(self):
        if hasattr(self,"ptrs"):
            self.free(self.ops,self.ptrs,len(self.ptrs))


def prepare(matrix,bits,method="split"):
    n = len(matrix)
    if method not in ("split","slices","openssl"):
        raise ValueError("Unknown method")
    split = method=="split"
    width,k,r = layout(n,bits,split)
    raw = b"".join(_pack(row,n,width) for row in matrix)
    if len(raw)!=n*n*width:
        raise ValueError("Wrong matrix size")
    ow = (2*k+1)*r//8
    if method=="openssl":
        a = _BNMatrix(raw,n,width)
    else:
        gemm = mkl()[0]
        stride = (3 if split else 2)*k
        a = (c.c_double*(n*n*stride//2))()
        lib.slices11(raw,n,width,k,r,a,split,(c.c_double*(16*k))())

    def apply(x,y):
        inputs = _pack(x,n,width)+_pack(y,n,width)
        output = c.create_string_buffer(2*n*ow)
        if method=="openssl":
            if not lib.bn11(a.ops,a.ptrs,(P*(2*n))(),c.create_string_buffer(inputs),
                            output,n,width,ow):
                raise ArithmeticError("BIGNUM call failed")
        else:
            tmp = (c.c_double*(n*stride))()
            accum = (c.c_double*(2*n*stride))()
            lib.solve11(gemm,a,inputs,n,width,k,r,split,tmp,accum,output)
        data = output.raw
        values = [int.from_bytes(data[i:i+ow],"little",signed=True)
                  for i in range(0,len(data),ow)]
        return values[:n],values[n:]
    return apply
