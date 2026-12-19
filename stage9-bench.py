"""One plan at a time. Save raw trials, print only aggregate ratios."""
import gc
import json
import platform
import random
import sys
from operator import mul
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from four_layouts import direct
from edge_groups import prepare as edge
from multiset_groups import prepare as multi
from aligned_four import prepare as aligned

GRID = [(128,64),(256,2048),(256,4096),(432,2048),(1592,16)]
BASES = {128:(4,4,4),256:(4,4,8),432:(6,6,6)}


def run(n,bits,seed):
    rng = random.Random(seed)
    def vector():
        return [(rng.getrandbits(bits-1)|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    matrix = [vector() for _ in range(n)]
    methods = {"direct":None,"stage8":edge,"stage9":multi}
    if n in BASES:
        methods["stage7"] = lambda mat: aligned(mat,BASES[n])
    names = list(methods)
    # Balanced first-order design, both directions for odd size.
    orders = [[names[(r+i)%4] for i in (0,1,3,2)] for r in range(4)] if len(names)==4 else [
        [names[(r+i*s)%3] for i in range(3)] for s in (1,-1) for r in range(3)]
    if seed%2:
        orders = [order[::-1] for order in orders[::-1]]
    rounds = []
    for order in orders:
        x,y = vector(),vector()
        want = tuple([sum(map(mul,row,v)) for row in matrix] for v in (x,y))
        times = {}
        for name in order:
            build = methods[name]
            gc.collect()
            gc.disable()
            try:
                start = perf_counter_ns()
                f = build(matrix) if build else None
                ready = perf_counter_ns() if build else start
                result = f(x,y) if build else direct(matrix,x,y)
                end = perf_counter_ns()
                del f
                freed = perf_counter_ns()
            finally:
                gc.enable()
            if result != want:
                raise ArithmeticError((name,n,bits,seed))
            times[name] = [ready-start,end-ready,freed-end]
            del result
        rounds.append(times)
    return dict(n=n,bits=bits,seed=seed,rounds=rounds)


def replay(data):
    expected = [(n,bits,91200+2*n+bits+rep) for rep in range(2)
                for n,bits in (GRID if rep==0 else reversed(GRID))]
    if [(c["n"],c["bits"],c["seed"]) for c in data["cases"]] != expected:
        raise ValueError("Missing or unexpected cases")
    for case in data["cases"]:
        names = {"direct","stage8","stage9"}
        if case["n"] in BASES:
            names.add("stage7")
        orders = [list(r) for r in case["rounds"]]
        if len(orders)!=(4 if len(names)==4 else 6):
            raise ValueError("Missing rounds")
        for r in case["rounds"]:
            if set(r)!=names or any(len(t)!=3 or min(t)<0 or t[1]<=0 for t in r.values()):
                raise ValueError("Bad timings")
        for pos in range(len(names)):
            if any(sum(order[pos]==name for order in orders)*len(names)!=len(orders)
                   for name in names):
                raise ValueError("Unbalanced order")
    report(data)


def report(data):
    for case in data["cases"]:
        rounds = case["rounds"]
        def ratio(name,metric):
            return median(metric(t["stage9"])/metric(t[name]) for t in rounds)
        print(case["n"],case["bits"],case["seed"],
              " ".join(f"{name} {ratio(name,lambda t:t[1]):.3f}/{ratio(name,sum):.3f}"
                       for name in sorted(rounds[0]) if name!="stage9"),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage9-local.json")
    if "--report" in sys.argv:
        replay(json.loads(path.read_text()))
    else:
        if path.exists():
            raise FileExistsError(path)
        data = dict(python=platform.python_version(),system=platform.system(),
                    cpu=platform.processor(),units="ns [build,apply,release]",cases=[])
        for rep in range(2):
            for n,bits in (GRID if rep==0 else reversed(GRID)):
                case = run(n,bits,91200+2*n+bits+rep)
                data["cases"].append(case)
                path.write_text(json.dumps(data,indent=1)+"\n")
                report({"cases":[case]})
