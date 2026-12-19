"""Balanced comparisons. One fresh matrix per case, fresh vectors per round."""
import gc
import json
import platform
import random
import sys
from operator import mul
from pathlib import Path
from time import perf_counter_ns
from four_layouts import direct, pair, prepare
from tiled_four import prepare as tiled

METHODS = ("direct","pair","stage5","stage6")
GRID = [((4,4,4),64),((4,4,8),512),((4,4,8),2048),((4,4,8),4096),((6,6,6),2048)]


def orders():
    for r in range(4):
        yield [METHODS[(r+i)%4] for i in (0,1,3,2)]


def measure(name, matrix, bases, x, y):
    gc.collect()
    gc.disable()
    try:
        t0 = perf_counter_ns()
        if name=="direct":
            t1 = t0
            result = direct(matrix,x,y)
        else:
            if name=="pair":
                f = pair(matrix)
            elif name=="stage5":
                f = prepare(matrix,bases)
            else:
                f = tiled(matrix,bases)
            t1 = perf_counter_ns()
            result = f(x,y)
        t2 = perf_counter_ns()
        if name!="direct":
            del f
        t3 = perf_counter_ns()
        return result,[t1-t0,t2-t1,t3-t2]
    finally:
        gc.enable()


def trial(bases,bits,seed):
    a,b,c = bases
    n = 2*a*b*c
    rng = random.Random(seed)
    def vector():
        return [(rng.getrandbits(bits-1)|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    matrix = [vector() for _ in range(n)]
    rounds = []
    for order in orders():
        x,y = vector(),vector()
        want = tuple([sum(map(mul,row,v)) for row in matrix] for v in (x,y))
        times = {}
        for name in order:
            actual,times[name] = measure(name,matrix,bases,x,y)
            if actual!=want:
                raise ArithmeticError((n,bits,name))
        rounds.append(times)
    return dict(n=n,radices=bases,bits=bits,seed=seed,rounds=rounds)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage6-int-local.json")
    if path.exists():
        raise FileExistsError(path)
    doc = dict(python=platform.python_version(),unit="ns",slots=["prepare","apply","release"],results=[])
    for i,(g,bits) in enumerate(GRID):
        row = trial(g,bits,63811+i)
        doc["results"].append(row)
        print(row["n"],bits,"verified",flush=True)
    with path.open("x",encoding="utf8") as f:
        json.dump(doc,f,separators=(",",":"))
        f.write("\n")
