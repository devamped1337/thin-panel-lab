"""Stage 18. Opt-in Windows x64 selector, with a separate AVX2 Toom-3 path."""
import ctypes as c
from functools import lru_cache

import select17 as prev
from select16 import N,P,Q,Snapshot,exact13,select13
from build18 import dll


@lru_cache(None)
def _native():
    if not dll.is_file() or not prev._native() or not c.windll.kernel32.IsProcessorFeaturePresent(40):
        return None
    lib = c.CDLL(str(dll))
    for name,args,result in (
        ("count15",(P,N,N),N),
        ("pack15",(P,N,P,P),None),
        ("convert18",(P,N,N,N,N,P,P),N),
        ("panel3",(P,N,N,N,N,P,P),None),
        ("rows3",(P,P,P,N,N,N,N,N,P,P,P,P),N),
    ):
        f = getattr(lib,name)
        f.argtypes,f.restype = args,result
    return lib


class Adaptive(prev.Adaptive):
    toom = None
    use_toom = False

    def _apply_dense(self,v):
        if not self.use_toom or self.n<192 or self.bits<3072:
            return super()._apply_dense(v)
        n,w = self.n,self.width
        t = (8*w)//60+1
        k = 3*t
        ow = (2*k+1)*20//8
        lib = _native()
        if self.toom is None:
            gemm = exact13.prev.mkl()[0]
            a = (c.c_int32*(n*n*k))()
            def build(lo,hi,matrix=self.matrix):
                if not lib.convert18(matrix.items,lo*n,hi*n,n*n,k,a,(c.c_int32*(16*k))()):
                    raise ArithmeticError("Unconsumed digit or carry")
            self._run(build)
            self.toom = a,gemm
        a,gemm = self.toom
        b = (c.c_double*(10*n*t))()
        out = c.create_string_buffer(2*n*ow)
        raw = b"".join(exact13._pack(z,n,w) for z in v.rows)
        lib.panel3(raw,n,w,t,20,b,(c.c_double*k)())
        def run(lo,hi):
            m = hi-lo
            if not lib.rows3(gemm,a,b,n,lo,m,t,20,(c.c_double*(m*n))(),
                             (c.c_double*(4*t*m))(),(c.c_int64*(4*k*m))(),out):
                raise ArithmeticError("Invalid Toom layout or inexact interpolation")
        self._run(run)
        self.last = "T"+str(self.workers)
        return exact13._result(out,ow,n)

    def _pack_matrix(self):
        matrix,n = self.matrix,self.n
        if matrix.words<1000000 or self.workers==1:
            return matrix.pack(self.lib)
        lib = _native()
        entries = (Q*(2*n*n))()
        chunks = {}
        def pack(lo,hi):
            start = c.byref(matrix.items,8*lo*n)
            count = (hi-lo)*n
            words = lib.count15(start,count,8*self.width-1)
            if words<0:
                raise OverflowError("Input exceeds signed storage")
            storage = (Q*max(1,words))()
            lib.pack15(start,count,c.byref(entries,16*lo*n),storage)
            chunks[lo] = storage
        self._run(pack)
        return entries,chunks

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
                if n>=64 and capacity>=16 and 3*work<=maximum:
                    ops = prev.old._limbs()
                elif (capacity>=16 and 25*work>=maximum) or 5*work>maximum:
                    gmp = exact13.prev.gmp()
                else:
                    ops = prev.old._limbs()
            except (OSError,AttributeError,ValueError):
                pass
        if gmp is None and ops is None and 5*work>maximum:
            if self.choice.startswith("G"):
                self.choice = "D1"+str(self.workers)
            return self._apply_dense(v)
        self.last = ("M" if gmp else "L" if ops else "V")+str(self.workers)
        if self.packed is None:
            self.packed = self._pack_matrix()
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
            return prev.launch(self,1,gmp[0],packed[0],panel[0],out,8*stride)
        if ops and n>=64 and 3*self.matrix.words<=n*n*capacity and 3*v.words<=2*n*capacity:
            if self.split_rows is None:
                self.split_rows = prev.split(packed[0],n,n)
            columns = prev.split(panel[0],2,n)
            self.last = "S"+str(self.workers)
            return prev.launch(self,4,ops,self.split_rows[0],columns[0],out,8*stride,scratch)
        return prev.launch(self,0,ops,packed[0],panel[0],out,8*stride,scratch)

    def close(self):
        super().close()
        self.toom = None


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True,*,toom=False):
    """Keep Stage 17 dense dispatch unless explicitly testing Toom-3."""
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    if not _native():
        return prev.prepare(matrix,bits,uses,max_workers,allow_gmp)
    plan = Adaptive(matrix,bits,max_workers,choice,allow_gmp,prev.old._native())
    plan.use_toom = toom
    return "adaptive",plan
