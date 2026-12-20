"""Differential tests and precision-bound checks for Stage 11."""
from operator import mul
from random import Random
from exact11 import prepare,layout

R = Random(81733)
methods = ("slices","split","openssl")


def check(n,bits):
    width = (bits+8)//8
    top = 1<<(width*8-1)
    def vec():
        return [R.choice((top-1,-top,-1,0,1,R.randrange(-top,top))) for _ in range(n)]
    a = [vec() for _ in range(n)]
    vectors = [(vec(),vec()),([-top]*n,[top-1]*n)]
    expected = [tuple([sum(map(mul,row,v)) for row in a] for v in pair) for pair in vectors]
    for name in methods:
        f = prepare(a,bits,name)
        for pair,ref in zip(vectors,expected):
            if f(*pair)!=ref:
                raise ArithmeticError((name,n,bits))
        del f


def stress(n,bits,split):
    width,k,r = layout(n,bits,split)
    # Near-extreme opposite digits. Leave the high end clear for byte rounding.
    val = sum((-(1<<(r-1)) if j<k//2 else (1<<(r-1))-1)<<(j*r)
              for j in range(min(k-1,(8*width-2)//r)))
    method = "split" if split else "slices"
    a = [[val]*n]*n
    got = prepare(a,bits,method)([val]*n,[-val]*n)
    expected = n*val*val
    if got!=([expected]*n,[-expected]*n):
        raise ArithmeticError((method,n,bits,"aligned"))


if __name__=="__main__":
    # For fixed side and byte width, magnitude bits do not affect the layout.
    checked=0
    for n in range(1,513):
        for width in range(1,514):
            for split in (False,True):
                w,k,r = layout(n,max(1,width*8-8),split)
                t = k//2 if split else k
                if not (w==width and k*r>8*w and (not split or k==2*t)
                        and n*t*(1<<(2*r if split else 2*r-2))<=2**53
                        and ((2*k+1)*r//8)*8>=16*w+9):
                    raise ArithmeticError((n,width,k,r))
                checked+=1
    cases = [(n,b) for n in (1,2,3,7,16,17) for b in
             (1,7,8,15,16,31,53,63,64,127,255,511,1023,1024,2048,4095,4096)]
    cases += [(33,4096),(128,1024),(256,64),(512,32)]
    for n,b in cases:
        check(n,b)
    for n,b in ((512,1024),(256,4096)):
        for split in (False,True):
            stress(n,b,split)
    for f in (lambda:prepare([],16),lambda:prepare([[1]],0),lambda:prepare([[0]],4097),
              lambda:prepare([[0,1]],8),lambda:prepare([[128]],7),
              lambda:prepare([[1]],7)([1],[]),lambda:prepare([[1]],7)([128],[1]),
              lambda:prepare([[0]],1,"unknown"),lambda:layout(513,1,True)):
        try:
            f()
        except (ValueError,OverflowError):
            continue
        raise ArithmeticError("invalid input accepted")
    print(checked,"layout checks,",6*len(cases)+4,"exact comparisons, 9 rejection cases")
