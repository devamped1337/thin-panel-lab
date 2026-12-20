"""Standalone comparison only. FLINT 3.6.0 from the pinned python-flint wheel."""
import ctypes as c
from functools import lru_cache
from hashlib import sha256

import exact13
import select16 as old
import select17
from build17 import dll

P,N,Q = old.P,old.N,old.Q
DIGEST = "aac725ed1c5dbb74c57230dda97634a87d6475e46acd54b3849d16c134a23e57"


@lru_cache(None)
def backend():
    folder = exact13.out/"vendor"/"python_flint.libs"
    path, = folder.glob("libflint*.dll")
    if sha256(path.read_bytes()).hexdigest()!=DIGEST:
        raise RuntimeError("Use the pinned FLINT build")
    ft = exact13.flint_module()
    if ft.__FLINT_VERSION__!="3.6.0" or ft.ctx.threads!=1:
        raise RuntimeError("Use a fresh process with one internal FLINT thread")
    dep = c.CDLL(str(path))
    dep.fmpz_mat_init.argtypes = (P,c.c_int64,c.c_int64)
    dep.fmpz_mat_clear.argtypes = (P,)
    dep.fmpz_mat_init.restype = dep.fmpz_mat_clear.restype = None
    names = "fmpz_set_ui_array fmpz_neg fmpz_get_signed_ui_array fmpz_mat_mul flint_get_num_threads"
    ops = (P*5)(*(c.cast(getattr(dep,k),P) for k in names.split()))
    bridge = c.CDLL(str(dll))
    bridge.load17.argtypes = (P,P,P,N)
    bridge.load17.restype = None
    bridge.product17.argtypes = (P,P,P,P,P,N,N,N)
    bridge.product17.restype = N
    return dep,ops,bridge


class Native(old.Adaptive):
    """Persistent, disjoint FLINT matrices per worker. Serial calls only."""
    def __init__(self,matrix,bits,workers=4):
        self.dep,self.ops,self.bridge = backend()
        super().__init__(matrix,bits,workers,"F",False,old._native())
        self.owned = []
        self.blocks = {}
        try:
            self.panel = self.allocate(self.n,2)
            entries,storage = self.matrix.pack(self.lib)
            for i in range(self.workers):
                lo,hi = i*self.n//self.workers,(i+1)*self.n//self.workers
                block = self.allocate(hi-lo,self.n)
                self.blocks[lo] = block,self.allocate(hi-lo,2)
                self.bridge.load17(self.ops,block,c.byref(entries,16*lo*self.n),0)
            pointers = [c.addressof(m) for pair in self.blocks.values() for m in pair]
            self.pointers = (P*len(pointers))(*pointers)
            self.output = c.create_string_buffer(16*self.n*self.stride)
            self.matrix = None
        except BaseException:
            self.close()
            raise
        self.last = "F"+str(self.workers)

    def allocate(self,r,k):
        a = (Q*4)()
        self.dep.fmpz_mat_init(a,r,k)
        self.owned.append(a)
        if not a[0] or tuple(a[1:])!=(r,k,k):
            raise RuntimeError("Unsupported FLINT matrix layout")
        return a

    def __call__(self,x,y):
        if not self.owned:
            raise RuntimeError("Closed plan")
        n,s = self.n,self.stride
        panel = old.Snapshot((x,y),n,2,self.width,self.lib).pack(self.lib)
        self.bridge.load17(self.ops,self.panel,panel[0],1)
        return select17.launch(self,3,self.ops,None,self.panel,self.output,8*s,matrices=self.pointers)

    def close(self):
        super().close()
        while self.owned:
            self.dep.fmpz_mat_clear(self.owned.pop())
