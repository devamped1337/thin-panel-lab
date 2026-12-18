"""Ordered polynomial identities, counts, and regressions for tiled_four."""
from collections import Counter
from pathlib import Path
from random import Random
from runpy import run_path
import unittest

import four_layouts as prior
from aligned_four import counts, prepare, corrections, merged


# Reuse the Stage 5 arithmetic types without changing the old proof runner.
types = run_path(str(Path(__file__).with_name("stage5-proof.py")))
Form, Mat, symbol = (types[k] for k in ("Form","Mat","symbol"))


class AlignedTest(unittest.TestCase):
    def test_coefficients(self):
        for bases in [(1,1,1),(1,1,3),(2,2,2),(3,3,1),(3,3,2),(2,2,5),(4,4,1)]:
            c = counts(bases)
            n = c["n"]
            matrix = [[symbol("A",i,j) for j in range(n)] for i in range(n)]
            x,y = ([symbol(v,i) for i in range(n)] for v in ("x","y"))
            Form.ops.clear()
            plan = prepare(matrix,bases)
            self.assertEqual(Form.ops,Counter(add=c["prepare_add"]))
            Form.ops.clear()
            result = plan(x,y)
            self.assertEqual(Form.ops,Counter(add=c["apply_add"],mul=c["products"]))
            self.assertEqual(len(result),2)
            for name,out in zip(("x","y"),result):
                self.assertEqual(len(out),n)
                for r,value in enumerate(out):
                    self.assertEqual(value.d,{(("A",r,j),(name,j)):1 for j in range(n)})

    def test_bucket_map(self):
        rng = Random(738)
        for g in [(1,1,3),(2,2,4),(3,3,1),(4,4,8),(6,6,6)]:
            m,_,c = g
            s = m*m*c
            A = [[rng.randrange(-100000,100001) for _ in range(2*s)] for _ in range(2*s)]
            fast = merged(A,g)
            self.assertEqual(sorted(fast),sorted(corrections(A,g)))
            self.assertEqual(len({(i,j) for i,j,_,_ in fast}),len(fast))
            self.assertEqual(len(fast),4*(s*(m+c)-m*c))
            self.assertEqual(len(corrections(A,g,False)),4*s*(2*m+c-2))

    def test_local_bound(self):
        # Relax the geometry. For a group of m rows let A be ANY m-subset,
        # and allow each row its own best middle line. This includes every
        # choice induced by independent block-local row/column permutations.
        from itertools import combinations, product
        for m,c in [(1,3),(2,1),(2,2),(2,5),(3,1),(3,2),(3,3),(4,1),(4,2)]:
            points = list(product(range(m),range(m),range(c)))
            lines = [{(x,j,z) for j in range(m)} for x in range(m) for z in range(c)]
            tails = [{(x,0,z) for z in range(c)} for x in range(m)]
            target = m*(m+c)-1
            best = m*m*c*m
            for a in combinations(points,m):
                A = set(a)
                total = sum(min(len(A|B|C) for B in lines) for C in tails)
                best = min(best,total)
                self.assertGreaterEqual(total,target)
            self.assertEqual(best,target)

    def test_reuse_noncommuting(self):
        rng = Random(806)
        for bases in [(2,2,4),(3,3,3)]:
            n = counts(bases)["n"]
            def vec():
                return [Mat(*(rng.randrange(101) for _ in range(4))) for _ in range(n)]
            matrix = [vec() for _ in range(n)]
            f = prepare(matrix,bases)
            for _ in range(3):
                x,y = vec(),vec()
                self.assertEqual(f(x,y),prior.direct(matrix,x,y))

    def test_overlapping_rows(self):
        # Exercise both row coincidences and the third-line intersection.
        bases = (3,3,5)
        n = counts(bases)["n"]
        A = [[i*n+j for j in range(n)] for i in range(n)]
        v,z = list(range(n)),[0]*n
        f = prepare(A,bases)
        for x,y in [(v,z),(z,v),(v,v),(z,z)]:
            self.assertEqual(f(x,y),prior.direct(A,x,y))

    def test_inputs(self):
        with self.assertRaises(ValueError):
            prepare([[0]*12 for _ in range(12)],(2,3,1))
        for bases in [(1,1),(2,0,2),(1,-1,-1),(1,True,1),(1,1,1)]:
            with self.assertRaises(ValueError):
                prepare([],bases)
        with self.assertRaises(ValueError):
            prepare([[0,0],[1,2]],(1,1,1))([0,1],[])


if __name__=="__main__":
    unittest.main()
