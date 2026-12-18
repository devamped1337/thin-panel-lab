"""Exact ordered coefficient tests and independent combinatorial checks."""
import unittest
from math import comb
from pathlib import Path
from random import Random
from runpy import run_path
import edge_groups as edges
import subset_groups as subsets
from four_layouts import direct

types = run_path(str(Path(__file__).with_name("stage5-proof.py")))
Form,Mat,symbol = (types[k] for k in ("Form","Mat","symbol"))


class Test(unittest.TestCase):
    def symbolic(self,n,build,count):
        A = [[symbol("A",i,j) for j in range(n)] for i in range(n)]
        x,y = ([symbol(v,j) for j in range(n)] for v in ("x","y"))
        Form.ops.clear()
        plan = build(A)
        self.assertEqual(Form.ops["mul"],0)
        result = plan(x,y)
        self.assertEqual(Form.ops["mul"],count)
        self.assertEqual(len(result),2)
        for v,col in zip(("x","y"),result):
            self.assertEqual(len(col),n)
            for i,item in enumerate(col):
                self.assertEqual(item.d,{(("A",i,j),(v,j)):1 for j in range(n)})

    def test_ordered_edges(self):
        for n in range(1,22):
            with self.subTest(n=n):
                self.symbolic(n,edges.prepare,edges.counts(n)["products"])

    def test_ordered_subsets(self):
        for m,t in [(4,1),(4,2),(6,2),(6,3),(7,3)]:
            c = subsets.counts(m,t)
            self.symbolic(c["n"],lambda A:subsets.prepare(A,m,t),c["products"])

    def test_graph_count(self):
        for n in range(6,106):
            labels,_ = edges.graph(n)
            groups = set()
            adj = 0
            margins = set()
            for i,A in enumerate(labels):
                for j,B in enumerate(labels):
                    if i==j:
                        continue
                    U = frozenset(A+B)
                    if len(U)==4:
                        groups.add(U)
                        for c in B:
                            if any(c in K and (A[0] in K or A[1] in K) for K in labels):
                                margins.add((i,c))
                    elif i<j:
                        adj += 1
            count = edges.counts(n)
            self.assertEqual((len(groups),adj,len(margins)),
                             (count["groups"],count["adjacent"],count["margins"]))

    def test_complete_count(self):
        for m in range(4,101):
            n = comb(m,2)
            self.assertEqual(edges.counts(n)["products"],subsets.counts(m,2)["products"])
            self.assertEqual(edges.counts(n)["products"],7*comb(m,4)+15*comb(m,3)+3*n)
        self.assertLess(edges.counts(2016)["products"]*4,5*2016**2)

    def test_order_and_reuse(self):
        rng = Random(83901)
        for n in [6,7,8,9,10,14,15,21,36]:
            def vec():
                return [Mat(*(rng.randrange(101) for _ in range(4))) for _ in range(n)]
            A = [vec() for _ in range(n)]
            f = edges.prepare(A)
            for _ in range(2):
                x,y = vec(),vec()
                self.assertEqual(f(x,y),direct(A,x,y))

    def test_large_labels(self):
        rng = Random(85672)
        for m,t in [(9,3),(8,4),(9,4),(10,5)]:
            n = comb(m,t)
            def vec():
                return [rng.randrange(-10**8,10**8) for _ in range(n)]
            A,x,y = [vec() for _ in range(n)],vec(),vec()
            self.assertEqual(subsets.prepare(A,m,t)(x,y),direct(A,x,y))

    def test_inputs(self):
        for A in [[],[[1,2]],[[1],[1,2]]]:
            with self.assertRaises(ValueError):
                edges.prepare(A)
        for n in (3,9):
            with self.assertRaises(ValueError):
                edges.prepare([[1]*n for _ in range(n)])([1],[1]*n)
        with self.assertRaises(ValueError):
            subsets.counts(5,3)


if __name__=="__main__":
    unittest.main()
