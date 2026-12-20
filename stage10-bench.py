"""Recreate Stage 9 inputs, compare native algorithms and digit widths."""
import gc
import json
import platform
import random
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from four_layouts import direct
from multiset_groups import prepare as reference

GRID = [(128,64),(256,2048),(256,4096),(432,2048),(1592,16)]
NAMES = ("direct10","group48","group10")


def timed(name,a,x,y,bits):
    from exact10 import prepare
    gc.collect()
    gc.disable()
    try:
        start = perf_counter_ns()
        if name=="direct":
            ready = start
            result = direct(a,x,y)
        else:
            f = reference(a) if name=="stage9" else prepare(
                a,bits,name!="direct10",fixed48=name=="group48")
            ready = perf_counter_ns()
            result = f(x,y)
        end = perf_counter_ns()
        if name!="direct":
            del f
        freed = perf_counter_ns()
    finally:
        gc.enable()
    return result,[ready-start,end-ready,freed-end]


def trial(n,bits,rep):
    seed = 91200+2*n+bits+rep
    rng = random.Random(seed)
    def vector():
        return [(rng.getrandbits(bits-1)|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    a = [vector() for _ in range(n)]
    x,y = vector(),vector()
    times = {}
    expected = None
    def measure(name):
        nonlocal expected
        result,record = timed(name,a,x,y,bits)
        if expected is None:
            expected = result
        elif expected!=result:
            raise ArithmeticError((name,n,bits,rep))
        times.setdefault(name,[]).append(record)
    refs = ["direct","stage9"]
    if not rep:
        for method in refs:
            measure(method)
    for i in range(3):
        order = NAMES[i:]+NAMES[:i]
        for method in (order[::-1] if rep else order):
            measure(method)
    if rep:
        for method in reversed(refs):
            measure(method)
    return dict(n=n,bits=bits,seed=seed,times=times)


def summary(c):
    t = c["times"]
    if set(t)!=set(NAMES)|{"direct","stage9"}:
        raise ValueError("Missing method")
    for name,records in t.items():
        if len(records)!=(3 if name in NAMES else 1) or any(
                len(r)!=3 or min(r)<0 or r[1]<=0 for r in records):
            raise ValueError("Invalid times")
    def speed(name,metric):
        return median(metric(r) for r in t[name])/median(metric(r) for r in t["group10"])
    return [c["n"],c["bits"],c["seed"],
            round(median(r[1] for r in t["group10"])/1e6,3),
            *[f"{speed(name,lambda r:r[1]):.3f}/{speed(name,sum):.3f}"
              for name in ("stage9","direct10","group48","direct")]]


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage10-local.json")
    grid = [(n,bits,rep) for rep in range(2) for n,bits in (GRID if not rep else reversed(GRID))]
    if "--report" in sys.argv:
        data = json.loads(path.read_text())
        if [(c["n"],c["bits"],c["seed"]) for c in data["cases"]]!=[
                (n,b,91200+2*n+b+r) for n,b,r in grid]:
            raise ValueError("Unexpected cases")
        for c in data["cases"]:
            print(*summary(c))
    else:
        if path.exists():
            raise FileExistsError(path)
        data = dict(python=platform.python_version(),system=platform.system(),
                    cpu=platform.processor(),units="ns [build,apply,release]",cases=[])
        for n,bits,rep in grid:
            c = trial(n,bits,rep)
            data["cases"].append(c)
            path.write_text(json.dumps(data,indent=1)+"\n")
            print(*summary(c),flush=True)
