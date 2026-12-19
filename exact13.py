"""Stage 13. CPython 3.12 setup adapter and optional FLINT comparator."""
import ctypes as c
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from build13 import dll, out
import exact12 as prev
from exact12 import _pack, _result, lib


@lru_cache(None)
def adapter():
    if not (sys.implementation.name=="cpython" and sys.version_info[:2]==(3,12)
            and sys.int_info[:2]==(30,4) and sys.byteorder=="little"
            and c.sizeof(c.c_void_p)==8 and int.__basicsize__==24 and int.__itemsize__==4
            and not hasattr(sys,"getobjects") and dll.is_file()):
        return None
    capture = c.PyDLL(str(dll)).snapshot13
    capture.argtypes = (c.c_void_p,c.py_object,c.py_object,c.c_int,c.c_void_p)
    capture.restype = c.c_int
    convert = c.CDLL(str(dll)).convert13
    convert.argtypes = (c.c_void_p,)+(c.c_int,)*6+(c.c_void_p,c.c_void_p)
    convert.restype = c.c_int
    return capture,convert


def prepare(matrix,bits,depth=1,workers=1):
    n = len(matrix)
    w,t,r = prev.layout(n,bits,depth)
    if type(workers)!=int or not 1<=workers<=8:
        raise ValueError("Expected 1..8 workers")
    if adapter() is None:
        return prev.prepare(matrix,bits,depth,workers)
    rows = tuple(tuple(row) for row in matrix)
    if len(rows)!=n or any(len(row)!=n for row in rows):
        raise ValueError("Expected square matrix")
    capture,convert = adapter()
    pointers = (c.c_void_p*(n*n))()
    if capture(c.pythonapi.PyTuple_GetItem,int,rows,n,pointers):
        raise TypeError("Expected exact built-in ints")
    blocks = 1<<depth
    k = t*blocks
    ow = (2*k+1)*r//8
    gemm = prev.mkl()[0]
    a = (c.c_int32*(k*n*n))()
    workers = min(workers,n)
    pool = ThreadPoolExecutor(workers) if workers>1 else None
    def build(i,pinned=rows):
        # The default argument pins the integer objects even if the caller
        # releases the original matrix while a worker is running.
        start,end = i*n//workers*n,(i+1)*n//workers*n
        if not convert(pointers,start,end,n*n,8*w-1,k,r,a,(c.c_int32*(16*k))()):
            raise OverflowError("Input exceeds signed storage")
    if pool:
        try:
            list(pool.map(build,range(workers)))
        except BaseException:
            pool.shutdown()
            raise
    else:
        build(0)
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


@lru_cache(None)
def flint_module():
    vendor = str(out/"vendor")
    sys.path.insert(0,vendor)
    try:
        import flint
    finally:
        sys.path.remove(vendor)
    return flint


def flint_prepare(matrix):
    ft = flint_module()
    a = ft.fmpz_mat(matrix)
    def apply(x,y):
        panel = ft.fmpz_mat([[u,v] for u,v in zip(x,y,strict=True)])
        result = a*panel
        return tuple(list(map(int,col)) for col in zip(*result.tolist()))
    return apply
