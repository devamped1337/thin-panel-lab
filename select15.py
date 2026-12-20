"""Opt-in adaptive two-column integer multiplication on Windows x64."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
from functools import lru_cache

from build15 import dll
import exact13
import select13

P, N, Q = c.c_void_p, c.c_int, c.c_uint64


@lru_cache(None)
def _native():
    if not dll.is_file() or not exact13.adapter():
        return None
    lib = c.CDLL(str(dll))
    for name, args, result in [
        ("count15", (P,N,N), N),
        ("pack15", (P,N,P,P), None),
        ("rows15", (P,P,P,N,N,N,N,P), None),
    ]:
        func = getattr(lib,name)
        func.argtypes,func.restype = args,result
    return lib


class _Snapshot:
    def __init__(self,rows,n,width,lib):
        self.rows = tuple(tuple(r) for r in rows)
        if any(len(r)!=n for r in self.rows):
            raise ValueError("Unexpected row length")
        self.count = n*len(self.rows)
        self.items = (P*self.count)()
        # snapshot13 requires n rows of n elements. Use the Python tuple
        # references directly for the two vectors instead.
        if len(self.rows)==n:
            get = exact13.adapter()[0]
            if get(c.pythonapi.PyTuple_GetItem,int,self.rows,n,self.items):
                raise TypeError("Expected exact built-in ints")
        else:
            for i,row in enumerate(self.rows):
                for j,value in enumerate(row):
                    if type(value) is not int:
                        raise TypeError("Expected exact built-in ints")
                    self.items[i*n+j] = id(value)
        self.words = lib.count15(self.items,self.count,8*width-1)
        if self.words < 0:
            raise OverflowError("Input exceeds signed storage")

    def pack(self,lib):
        entries = (Q*(2*self.count))()
        storage = (Q*max(1,self.words))()
        lib.pack15(self.items,self.count,entries,storage)
        return entries,storage


class Adaptive:
    """Use prepare(). Serial calls only. close() releases both cached plans."""
    def __init__(self,matrix,bits,uses,max_workers,allow_gmp,lib):
        self.n = n = len(matrix)
        self.bits,self.uses = bits,uses
        self.max_workers,self.allow_gmp = max_workers,allow_gmp
        self.workers = min(n,4 if max_workers>=4 else 1)
        self.width = exact13.prev.layout(n,bits,1)[0]
        self.stride = 2*((8*self.width+63)//64)+1
        self.lib = lib
        self.matrix = _Snapshot(matrix,n,self.width,lib)
        if len(self.matrix.rows)!=n:
            raise ValueError("Expected square matrix")
        self.fixed = self.packed = self.pool = None
        self.last = None

    def __call__(self,x,y):
        if self.matrix is None:
            raise RuntimeError("Closed plan")
        n = self.n
        v = _Snapshot((x,y),n,self.width,self.lib)
        # Conservative work proxy. Use all lengths, not a sample of entries.
        capacity = (self.bits+63)//64
        work = self.matrix.words*v.words
        maximum = 2*n**3*capacity**2
        gmp = None
        if self.allow_gmp and capacity>=16 and 25*work>=maximum and 3*work<=maximum:
            try:
                gmp = exact13.prev.gmp()
            except (OSError,AttributeError,ValueError):
                pass
        if gmp is None and 5*work > maximum:
            if self.fixed is None:
                self.fixed = select13.prepare(self.matrix.rows,self.bits,self.uses,
                                              self.max_workers,self.allow_gmp)
            self.last,plan = self.fixed
            return plan(*v.rows)
        self.last = ("M" if gmp else "V")+str(self.workers)
        if self.packed is None:
            self.packed = self.matrix.pack(self.lib)
        panel = v.pack(self.lib)
        stride = self.stride
        out = c.create_string_buffer(16*n*stride)
        packed = self.packed  # Pin both arrays until all native reads finish.
        def run(i):
            lo,hi = i*n//self.workers,(i+1)*n//self.workers
            if gmp:
                exact13.lib.gmp12(gmp[0],packed[0],panel[0],out,n,lo,hi,8*stride)
            else:
                self.lib.rows15(packed[0],panel[0],out,n,lo,hi,stride,(Q*(4*stride))())
        if self.workers>1:
            if self.pool is None:
                self.pool = ThreadPoolExecutor(self.workers)
            list(self.pool.map(run,range(self.workers)))
        else:
            run(0)
        return exact13.prev._result(out,8*stride,n)

    def close(self):
        if self.pool:
            self.pool.shutdown()
        if self.fixed:
            self.fixed[1].close()
        self.matrix = self.packed = self.fixed = self.pool = None


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    """Stage 13 interface. Adaptive plans report the actual path via plan.last."""
    n = len(matrix)
    select13.choose(n,bits,uses,max_workers,allow_gmp)
    lib = _native()
    if lib is None:
        return select13.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,uses,max_workers,allow_gmp,lib)
