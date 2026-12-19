"""Ordered polynomial identities, counts, and regressions for tiled_four."""
from collections import Counter
from pathlib import Path
from random import Random
from runpy import run_path
import unittest

import four_layouts as prior
from tiled_four import counts, prepare, corrections


# Reuse the Stage 5 arithmetic types without changing the old proof runner.
types = run_path(str(Path(__file__).with_name("stage5-proof.py")))
Form, Mat, symbol = (types[k] for k in ("Form","Mat","symbol"))


class TiledTest(unittest.TestCase):
    def test_coefficients(self):
        for bases in [(1,1,1),(1,2,3),(2,2,2),(3,2,1),(2,3,4),(2,2,5)]:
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

    def test_buckets(self):
        # Independently enumerate all twelve ordered layout pairs.
        for bases in [(1,3,2),(2,3,4),(4,5,6)]:
            n = counts(bases)["n"]
            a,b,c = bases
            A = [[r*n+t+1 for t in range(n)] for r in range(n)]
            # Tag each bucket by layout, shared digit, row and column.
            table = Counter()
            for rows,cols in prior.geometry(bases):
                vals = [A[i][j] for i,j in zip(rows,cols)]
                for h in range(4):
                    for axis in range(3):
                        k = h^(axis+1)
                        key = (h,axis,rows[h],cols[k])
                        table[key,0] += vals[h]
                        table[key,1] += vals[k]
            it = iter(corrections(A,bases))
            for h in range(4):
                for axis,base in enumerate(bases):
                    for _ in range(n//2*base):
                        i,j,left,right = next(it)
                        key = (h,axis,i,j)
                        self.assertEqual((table.pop((key,0)),table.pop((key,1))),(left,right))
            self.assertFalse(table)
            self.assertIsNone(next(it,None))

    def test_reuse_noncommuting(self):
        rng = Random(806)
        for bases in [(2,1,4),(3,2,3)]:
            n = counts(bases)["n"]
            def vec():
                return [Mat(*(rng.randrange(101) for _ in range(4))) for _ in range(n)]
            matrix = [vec() for _ in range(n)]
            f = prepare(matrix,bases)
            for _ in range(3):
                x,y = vec(),vec()
                self.assertEqual(f(x,y),prior.direct(matrix,x,y))

    def test_overlapping_rows(self):
        # With b=1 every tile aliases the two row pairs.
        bases = (3,1,5)
        n = counts(bases)["n"]
        A = [[i*n+j for j in range(n)] for i in range(n)]
        v,z = list(range(n)),[0]*n
        f = prepare(A,bases)
        for x,y in [(v,z),(z,v),(v,v),(z,z)]:
            self.assertEqual(f(x,y),prior.direct(A,x,y))

    def test_inputs(self):
        for bases in [(1,1),(2,0,2),(1,-1,-1),(1,True,1),(1,1,1)]:
            with self.assertRaises(ValueError):
                prepare([],bases)
        with self.assertRaises(ValueError):
            prepare([[0,0],[1,2]],(1,1,1))([0,1],[])


if __name__=="__main__":
    unittest.main()
