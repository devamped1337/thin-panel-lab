"""Opt-in Stage 20 value-aware dense dispatch. Serial calls per plan."""
import select19
from select16 import select13


def reduce_column(column,capacity,width):
    """Return offset, shift and small residuals, or None for a wide column."""
    n = len(column)
    # A sample picks a candidate only. Every entry contributes to the gate.
    center = sorted(column[i*n//9] for i in range(9))[4]
    delta = [v-center for v in column]
    mask = 0
    for v in delta:
        mask |= abs(v)
    shift = (mask & -mask).bit_length()-1 if mask else 0
    if shift>=8*width-64*(capacity//8):
        # With a sufficiently long shared suffix the raw arithmetic shifts
        # already fit. Keeping only the suffix can make the offset zero.
        center &= (1<<shift)-1
        delta = [v>>shift for v in column]
    elif shift:
        delta = [v>>shift for v in delta]
    limit = 1<<(8*width-1)
    budget = n*capacity//8
    for v in delta:
        budget -= (v.bit_length()+63)//64
        if budget<0 or v < -limit or v>=limit:
            return None
    return center,shift,delta


class Adaptive(select19.Adaptive):
    row_sums = None

    def _apply_dense(self,v):
        n = self.n
        if n<192 or self.bits<3072:
            return super()._apply_dense(v)
        capacity = (self.bits+63)//64
        reduced = []
        for col in v.rows:
            part = reduce_column(col,capacity,self.width)
            if part is None:
                break
            reduced.append(part)
        if len(reduced)==2:
            # The per-column gate bounds normalized work below 1/5, so
            # Stage 18 dispatches to compact arithmetic even without GMP.
            if self.row_sums is None and any(c for c,_,_ in reduced):
                self.row_sums = tuple(map(sum,self.matrix.rows))
            if not any(reduced[0][2]) and not any(reduced[1][2]):
                self.last = "constant"
                return tuple([c*t for t in self.row_sums] if c else [0]*n for c,_,_ in reduced)
            products = super().__call__(reduced[0][2],reduced[1][2])
            for out,(center,shift,_) in zip(products,reduced):
                if center:
                    for i,total in enumerate(self.row_sums):
                        out[i] = (out[i]<<shift)+center*total
                elif shift:
                    for i in range(n):
                        out[i] <<= shift
            self.last = "R-"+self.last
            return products
        return super()._apply_dense(v)

    def close(self):
        super().close()
        self.row_sums = None


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    choice = select13.choose(len(matrix),bits,uses,max_workers,allow_gmp)
    if not select19._native():
        return select19.prepare(matrix,bits,uses,max_workers,allow_gmp)
    return "adaptive",Adaptive(matrix,bits,max_workers,choice,allow_gmp,select19.scanner())
