"""Exact-integer cost crossover, including fresh precomputation each round."""
from four_layouts import counts, prepare, pair, direct
from itertools import permutations
from statistics import median
from operator import mul
from time import perf_counter_ns as clock
from pathlib import Path
import argparse
import gc
import json
import platform
import random

GRID = [((4,4,4),64),((4,4,8),64),((4,4,8),512),((4,4,8),2048),
        ((4,4,8),4096),((6,6,6),512),((6,6,6),2048)]
ORDER = list(permutations(("direct","pair","four")))


def trial(bases,bits,seed):
    n = counts(bases)["n"]
    rng = random.Random(seed)
    def vector():
        return [(rng.getrandbits(bits-1) | (1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    matrix = [vector() for _ in range(n)]
    rounds = []
    for order in ORDER:
        x,y = vector(),vector()
        expected = tuple([sum(map(mul,row,v)) for row in matrix] for v in (x,y))
        row = {}
        for method in order:
            gc.collect()
            gc.disable()
            try:
                t0=clock()
                if method=="direct":
                    t1=t0
                    actual=direct(matrix,x,y)
                else:
                    f=pair(matrix) if method=="pair" else prepare(matrix,bases)
                    t1=clock()
                    actual=f(x,y)
                t2=clock()
                if method!="direct":
                    del f
                t3=clock()
            finally:
                gc.enable()
            if actual!=expected:
                raise ArithmeticError((n,bits,method))
            row[method]=[t1-t0,t2-t1,t3-t2]
        rounds.append(row)
    return dict(radices=bases,n=n,bits=bits,seed=seed,rounds=rounds)


def summarize(r):
    def speed(other,full):
        def measure(t):
            return sum(t) if full else t[1]
        vals=[measure(x[other])/measure(x["four"]) for x in r["rounds"]]
        return [round(median(vals),5),sum(v>1 for v in vals)]
    return [speed(k,f) for k in ("direct","pair") for f in (False,True)]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("stage5-int-local.json"))
    args=p.parse_args()
    if args.out.exists():
        p.error("Use a fresh output path")
    doc=dict(python=platform.python_version(),unit="ns",slots=["prepare","apply","release"],results=[])
    for i,(bases,bits) in enumerate(GRID):
        r=trial(bases,bits,33107+i)
        doc["results"].append(r)
        print(r["n"],bits,summarize(r),flush=True)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(doc,f,separators=(",",":"))
        f.write("\n")
