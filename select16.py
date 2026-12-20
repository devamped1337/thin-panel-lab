"""Opt-in width-aware plans with exact integer drains between GEMM batches."""
import ctypes as c
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from build16 import dll
import exact13
import select13
from select15 import _Snapshot

P,N,Q = c.c_void_p,c.c_int,c.c_uint64


@lru_cache(None)
def _native():
    if not dll.is_file() or not exact13.adapter():
        return None
    lib = c.CDLL(str(dll))
    lib.scan = c.PyDLL(str(dll)).scan16
    lib.scan.argtypes = (P,c.py_object,c.py_object,N,N,N,P)
    lib.scan.restype = N
    for name,args in [
        ("pack15",(P,N,P,P)),
        ("compact16",(P,P,P,N,N,N,N,P,P)),
        ("rows16",(P,P,P,N,N,N,N,N,N,P,P,P,P)),
    ]:
        func = getattr(lib,name)
        func.argtypes,func.restype = args,None
    return lib


@lru_cache(None)
def _limbs():
    _,dep,_ = exact13.prev.gmp()
    return (P*3)(*(c.cast(getattr(dep,"__gmpn_"+s),P) for s in ("addmul_1","mul","add_n")))


class Snapshot(_Snapshot):
    def __init__(self,rows,n,nr,width,lib):
        self.rows = tuple(tuple(r) for r in rows)
        if len(self.rows)!=nr or any(len(row)!=n for row in self.rows):
            raise ValueError("Unexpected input dimensions")
        self.count = n*nr
        self.items = (P*self.count)()
        self.words = lib.scan(c.pythonapi.PyTuple_GetItem,int,self.rows,nr,n,8*width-1,self.items)
        if self.words==-1:
            raise TypeError("Expected exact built-in ints")
        if self.words<0:
            raise OverflowError("Input exceeds signed storage")


def layout(n,bits,depth):
    width = exact13.prev.layout(n,bits,depth)[0]
    r = 23-depth-(n>256)
    return width,(8*width)//(r<<depth)+1,r


class Adaptive:
    """Serial calls only. Use prepare() and close the plan when finished."""
    def __init__(self,matrix,bits,workers,choice,allow_gmp,lib):
        self.n = n = len(matrix)
        self.bits,self.choice,self.allow_gmp = bits,choice,allow_gmp
        self.workers = min(n,4 if workers>=4 else 1)
        self.width = exact13.prev.layout(n,bits,1)[0]
        self.stride = 2*((8*self.width+63)//64)+1
        self.lib = lib
        self.matrix = Snapshot(matrix,n,n,self.width,lib)
        self.fixed = self.packed = self.pool = self.last = None

    def _run(self,fn):
        if self.workers==1:
            fn(0,self.n)
            return
        if self.pool is None:
            self.pool = ThreadPoolExecutor(self.workers)
        def run(i):
            fn(i*self.n//self.workers,(i+1)*self.n//self.workers)
        list(self.pool.map(run,range(self.workers)))

    def _dense(self,depth):
        n = self.n
        w,t,r = layout(n,self.bits,depth)
        blocks = 1<<depth
        k = t*blocks
        ow = (2*k+1)*r//8
        gemm = exact13.prev.mkl()[0]
        convert = exact13.adapter()[1]
        a = (c.c_int32*(k*n*n))()
        def build(lo,hi,matrix=self.matrix):
            if not convert(matrix.items,lo*n,hi*n,n*n,8*w-1,k,r,a,(c.c_int32*(16*k))()):
                raise OverflowError("Digit conversion failed")
        self._run(build)
        return gemm,a,t,r,blocks,k,ow

    def _apply_dense(self,v):
        n,w = self.n,self.width
        depth = int(self.choice[1])
        if self.fixed is None:
            self.fixed = self._dense(depth)
        gemm,a,t,r,blocks,k,ow = self.fixed
        self.last = f"D{depth}{self.workers}"
        b = (c.c_double*(2*n*t*3**depth))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        exact13.lib.panel12(raw,n,w,t,r,blocks,b,(c.c_double*k)())
        def run(lo,hi):
            m = hi-lo
            self.lib.rows16(gemm,a,b,n,lo,m,t,r,blocks,(c.c_double*(m*n))(),
                            (c.c_double*(4*t*m))(),(c.c_int64*(4*k*m))(),out)
        self._run(run)
        return exact13._result(out,ow,n)

    def __call__(self,x,y):
        if self.matrix is None:
            raise RuntimeError("Closed plan")
        n = self.n
        v = Snapshot((x,y),n,2,self.width,self.lib)
        capacity = (self.bits+63)//64
        work = self.matrix.words*v.words
        maximum = 2*n**3*capacity**2
        gmp = ops = None
        if self.allow_gmp and (3*work<=maximum or self.choice.startswith("G")):
            try:
                if (capacity>=16 and 25*work>=maximum) or 5*work>maximum:
                    gmp = exact13.prev.gmp()
                else:
                    ops = _limbs()
            except (OSError,AttributeError,ValueError):
                pass
        if gmp is None and 5*work>maximum:
            if self.choice.startswith("G"):
                self.choice = "D1"+str(self.workers)
            return self._apply_dense(v)
        self.last = ("M" if gmp else "L" if ops else "V")+str(self.workers)
        if self.packed is None:
            self.packed = self.matrix.pack(self.lib)
        panel = v.pack(self.lib)
        stride = self.stride
        out = c.create_string_buffer(16*n*stride)
        packed = self.packed
        def run(lo,hi):
            if gmp:
                exact13.lib.gmp12(gmp[0],packed[0],panel[0],out,n,lo,hi,8*stride)
            else:
                self.lib.compact16(packed[0],panel[0],out,n,lo,hi,stride,(Q*(5*stride))(),ops)
        self._run(run)
        return exact13.prev._result(out,8*stride,n)

    def close(self):
        if self.pool:
            self.pool.shutdown()
        self.matrix = self.packed = self.fixed = self.pool = None


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    """Stage 13 interface. The last selected route is available on adaptive plans."""
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    lib = _native()
    if lib is None:
        return select13.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,lib)
