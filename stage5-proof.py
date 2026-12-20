"""Exhaustive coefficient checks for small shapes and counted arithmetic."""
from collections import Counter
from random import Random
from four_layouts import counts, direct, geometry, prepare
import unittest


class Form:
    """Free integer linear combinations of ordered words of length 1 or 2."""
    ops=Counter()

    def __init__(self, terms):
        self.d={key:v for key,v in terms.items() if v}

    def add(self, other, sign):
        Form.ops["add"]+=1
        if other==0:
            return self
        terms=self.d.copy()
        for key,v in other.d.items():
            terms[key]=terms.get(key,0)+sign*v
        return Form(terms)

    def __add__(self,other):
        return self.add(other,1)

    __radd__=__add__

    def __sub__(self,other):
        return self.add(other,-1)

    def __mul__(self,other):
        Form.ops["mul"]+=1
        # Refuse any unexpected ordering or higher-degree product.
        if not all(len(k)==1 and k[0][0]=="A" for k in self.d) or not all(
                len(k)==1 and k[0][0] in ("x","y") for k in other.d):
            raise ValueError("Not a left matrix form times a right vector form")
        return Form({i+j:a*b for i,a in self.d.items() for j,b in other.d.items()})


def symbol(*name):
    return Form({(name,):1})


def prove(radices):
    c=counts(radices)
    n=c["n"]
    a=[[symbol("A",i,j) for j in range(n)] for i in range(n)]
    x,y=([symbol(v,i) for i in range(n)] for v in ("x","y"))
    Form.ops.clear()
    apply=prepare(a,radices)
    if Form.ops!=Counter(add=c["prepare_add"]):
        raise ArithmeticError(Form.ops)
    Form.ops.clear()
    out=apply(x,y)
    if Form.ops!=Counter(mul=c["products"],add=c["apply_add"]):
        raise ArithmeticError(Form.ops)
    for v,col in zip(("x","y"),out):
        for i,f in enumerate(col):
            want={(("A",i,j),(v,j)):1 for j in range(n)}
            if f.d!=want:
                raise ArithmeticError((radices,v,i))
    return c


class Mat(tuple):
    """2x2 matrices over integers modulo 101."""
    def __new__(cls,*items):
        return tuple.__new__(cls,[v%101 for v in items])

    def __add__(self,b):
        if b==0:
            return self
        return Mat(*(x+y for x,y in zip(self,b)))

    __radd__=__add__

    def __sub__(self,b):
        return Mat(*(x-y for x,y in zip(self,b)))

    def __mul__(self,t):
        a,b,c,d=self
        x,y,z,w=t
        return Mat(a*x+b*z,a*y+b*w,c*x+d*z,c*y+d*w)


class Test(unittest.TestCase):
    def test_all_coefficients(self):
        for bases in [(1,1,1),(1,2,3),(2,2,2),(3,2,2),(2,3,4)]:
            prove(bases)

    def test_noncommuting(self):
        self.assertNotEqual(Mat(1,0,0,0)*Mat(0,1,0,0),Mat(0,1,0,0)*Mat(1,0,0,0))
        rng=Random(42)
        for radices in [(2,2,2),(2,3,4)]:
            n=counts(radices)["n"]
            def vec():
                return [Mat(*(rng.randrange(101) for _ in range(4))) for _ in range(n)]
            a,x,y=[vec() for _ in range(n)],vec(),vec()
            self.assertEqual(prepare(a,radices)(x,y),direct(a,x,y))

    def test_layouts(self):
        for radices in [(2,3,4),(4,4,8),(5,5,5)]:
            s=counts(radices)["n"]//2
            layout=list(geometry(radices))
            for h in range(4):
                cells={(r[h],c[h]) for r,c in layout}
                self.assertEqual(cells,{(i+s*(h//2),j+s*(h%2)) for i in range(s) for j in range(s)})

    def test_threshold(self):
        for a in range(1,20):
            for b in range(1,20):
                for c in range(1,20):
                    t=counts((a,b,c))
                    self.assertEqual(t["products"]<t["hopcroft_kerr"],a*b*c>=8*(a+b+c))

    def test_inputs(self):
        for radices in [(2,0,1),(1,1),(-1,-1,3),(1,1,1)]:
            with self.assertRaises(ValueError):
                prepare([],radices)
        with self.assertRaises(ValueError):
            prepare([[1,2],[3,4]],(1,1,1))([1],[2,3])


if __name__=="__main__":
    unittest.main()
