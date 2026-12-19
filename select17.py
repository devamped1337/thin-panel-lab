"""Opt-in synchronous Windows x64 plans. Serial calls on each plan only."""
import ctypes as c
from functools import lru_cache

from build17 import dll
import select16 as old
from select16 import P,N,Q,Snapshot,exact13,select13


@lru_cache(None)
def _native():
    if not dll.is_file() or not old._native() or not hasattr(c.pythonapi,"_PyLong_FromByteArray"):
        return None
    lib = c.CDLL(str(dll))
    lib.split17.argtypes = (P,N,N)
    lib.split17.restype = None
    lib.launch17.argtypes = (P,N,N,N,N,N,N,N,P,P,P,P,P,P)
    lib.launch17.restype = N
    lib.unpack = c.PyDLL(str(dll)).unpack17
    lib.unpack.argtypes = (P,P,P,c.py_object,c.py_object,P,N,N)
    lib.unpack.restype = N
    lib.newlong = getattr(c.pythonapi,"_PyLong_New",None)
    names = ("CreateThreadpoolWork","SubmitThreadpoolWork",
             "WaitForThreadpoolWorkCallbacks","CloseThreadpoolWork")
    lib.poolops = (P*4)(*(c.cast(getattr(c.windll.kernel32,k),P) for k in names))
    return lib


def launch(plan,kind,ops,a,b,out,bytes_per_int,scratch=None,matrices=None,t=0,r=0,blocks=0):
    lib = _native()
    if not lib.launch17(lib.poolops,plan.workers,kind,plan.n,plan.stride,t,r,blocks,
                        ops,a,b,out,scratch,matrices):
        raise RuntimeError("Worker count or internal FLINT thread setting changed")
    left,right = [None]*plan.n,[None]*plan.n
    if not lib.unpack(c.pythonapi._PyLong_FromByteArray,c.pythonapi.PyList_SetItem,lib.newlong,
                      left,right,out,plan.n,bytes_per_int):
        raise RuntimeError("Output conversion failed")
    return left,right


def split(entries,rows,n):
    small = (c.c_int64*(rows*n))()
    idx = (c.c_int*(rows*(n+1)))()
    ptrs = (P*3)(c.addressof(entries),c.addressof(small),c.addressof(idx))
    _native().split17(ptrs,rows,n)
    return ptrs,small,idx


class Adaptive(old.Adaptive):
    # Conservative policy after a regression with a 47 MiB digit matrix.
    # The benchmark can force the original candidate to reproduce the loss.
    _keep_large_dense = True
    split_rows = None
    dense_workspace = None
    compact_workspace = None

    def _apply_dense(self,v):
        n,w = self.n,self.width
        depth = int(self.choice[1])
        if self.fixed is None:
            self.fixed = self._dense(depth)
        gemm,a,t,r,blocks,k,ow = self.fixed
        if self._keep_large_dense and c.sizeof(a)>=32*1024**2:
            result = super()._apply_dense(v)
            self.last = f"legacy-D{depth}{self.workers}"
            return result
        self.last = f"D{depth}{self.workers}"
        if self.dense_workspace is None:
            self.dense_workspace = ((c.c_double*(2*n*t*3**depth))(),
                                    c.create_string_buffer(2*n*ow),
                                    (Q*(n*(n+4*t*(1+blocks))))())
        b,out,scratch = self.dense_workspace
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        exact13.lib.panel12(raw,n,w,t,r,blocks,b,(c.c_double*k)())
        return launch(self,2,gemm,a,b,out,ow,scratch,t=t,r=r,blocks=blocks)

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
                    ops = old._limbs()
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
        if self.compact_workspace is None:
            self.compact_workspace = (c.create_string_buffer(16*n*stride),
                                      (Q*(5*stride*self.workers))())
        out,scratch = self.compact_workspace
        packed = self.packed
        if gmp:
            # mpz_export writes only significant words. Reused high bytes must be zero.
            c.memset(out,0,c.sizeof(out))
            return launch(self,1,gmp[0],packed[0],panel[0],out,8*stride)
        if ops and n>=64:
            if self.split_rows is None:
                self.split_rows = split(packed[0],n,n)
            columns = split(panel[0],2,n)
            self.last = "S"+str(self.workers)
            return launch(self,4,ops,self.split_rows[0],columns[0],out,8*stride,scratch)
        return launch(self,0,ops,packed[0],panel[0],out,8*stride,scratch)

    def close(self):
        super().close()
        self.compact_workspace = self.dense_workspace = self.split_rows = None


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    if not _native():
        return old.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,old._native())
