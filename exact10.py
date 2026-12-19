"""Opt-in exact signed integer plans for Windows x64. Build with build10.py."""
import ctypes as ct
from math import isqrt
from build10 import dll

_lib = ct.CDLL(str(dll))
P,B,N = ct.c_void_p,ct.c_char_p,ct.c_int
_lib.prepare10.argtypes = (P,B,N,N,N,N)
_lib.apply10.argtypes = (P,B,P,P,P,N,N,N,N)
_lib.prepare10.restype = _lib.apply10.restype = None


def _pack(values,count,width):
    raw = b"".join(int.to_bytes(v,width,"little",signed=True) for v in values)
    if len(raw)!=count*width:
        raise ValueError("Incorrect input length")
    return raw


def prepare(matrix,bits,grouped=True,*,fixed48=False):
    """Snapshot M, returning a callable for two columns. bits excludes sign.
    Inputs must fit the signed storage rounded up to whole bytes of the selected digit layout.
    """
    n = len(matrix)
    if not 1<=n<=2048 or type(bits)!=int or not 1<=bits<=4127:
        raise ValueError("Require side 1..2048, bits 1..4127")
    radix = 48 if fixed48 else (54 if n<=512 else 52)
    k = (8*((bits+8)//8)+radix-1)//radix
    m = (isqrt(8*n-1)+1)//2 if grouped else 0
    width = k*radix//8
    raw = b"".join(_pack(row,n,width) for row in matrix)
    if len(raw)!=n*n*width:
        raise ValueError("Incorrect matrix size")
    storage = ct.create_string_buffer(8*(n*n+2*n*m)*k)
    _lib.prepare10(storage,raw,n,k,m,radix)
    out_width = (2*k+1)*radix//8

    def apply(x,y):
        data = _pack(x,n,width)+_pack(y,n,width)
        out = ct.create_string_buffer(2*n*out_width)
        xy = ct.create_string_buffer(16*n*k)
        scratch = ct.create_string_buffer(16*(2*n+2)*2*k+15)
        aligned = (ct.addressof(scratch)+15)&~15
        _lib.apply10(storage,data,out,xy,aligned,n,k,m,radix)
        buf = out.raw
        values = [int.from_bytes(buf[i:i+out_width],"little",signed=True)
                  for i in range(0,len(buf),out_width)]
        return values[:n],values[n:]
    return apply
