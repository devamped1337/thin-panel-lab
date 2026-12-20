"""Stage 12 integer benchmark. One method resident at a time."""
import gc
import json
import platform
import random
import sys
from operator import mul
from pathlib import Path
from statistics import median
from time import perf_counter_ns

GRID = [(128,1024),(256,1024),(256,2048),(256,4096)]
METHODS = ("G1","D2x4","D1x1","S11","G4","D2x1","D2x8","D1x4","D2x2")


def create(matrix,bits,name):
    import exact11, exact12
    if name=="S11":
        return exact11.prepare(matrix,bits)
    if name.startswith("G"):
        return exact12.GMP(matrix,bits,int(name[1]))
    return exact12.prepare(matrix,bits,int(name[1]),int(name[-1]))


def inputs(n,bits,seed,count):
    rng = random.Random(seed)
    def vec():
        return [(rng.getrandbits(bits-1)|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    a = [vec() for _ in range(n)]
    vectors = [(vec(),vec()) for _ in range(count)]
    return a,vectors


def measure(a,vectors,bits,name,targets):
    gc.collect()
    gc.disable()
    try:
        start = perf_counter_ns()
        plan = create(a,bits,name)
        ready = perf_counter_ns()
        times = []
        for i,(x,y) in enumerate(vectors):
            t = perf_counter_ns()
            got = plan(x,y)
            times.append(perf_counter_ns()-t)
            if targets[i] is None:
                targets[i]=got
            if got!=targets[i]:
                raise ArithmeticError((name,len(a),bits,i))
            del got
        t = perf_counter_ns()
        if hasattr(plan,"close"):
            plan.close()
        del plan
        return [ready-start,*times,perf_counter_ns()-t]
    finally:
        gc.enable()


def trial(n,bits,rep):
    seed = 120000+2*n+bits+rep
    a,vectors = inputs(n,bits,seed,3)
    # Independent Python oracle for the first pair, cross-method checks on all three.
    targets = [tuple([sum(map(mul,row,v)) for row in a] for v in vectors[0]),None,None]
    order = list(METHODS)
    pos = GRID.index((n,bits))
    order = order[pos:]+order[:pos]
    if rep:
        order.reverse()
    times = {name:measure(a,vectors,bits,name,targets) for name in order}
    return dict(n=n,bits=bits,seed=seed,ns=times)


def summary(case):
    ns = case["ns"]
    if set(ns)!=set(METHODS) or any(len(row)!=5 or min(row)<=0 for row in ns.values()):
        raise ValueError("Invalid trial")
    def pair(name):
        a,b,c,d,e = ns[name]
        return median([b,c,d]),a+b+e
    def fmt(name):
        p,q = pair(name)
        return f"{p/1e6:.2f}/{q/1e6:.2f}"
    return [case["n"],case["bits"],case["seed"],*(fmt(name) for name in METHODS)]


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage12-local.json")
    grid = [(n,b,r) for r in (0,1) for n,b in (GRID if not r else reversed(GRID))]
    if "--report" in sys.argv:
        data = json.loads(path.read_text())
        if [(c["n"],c["bits"],c["seed"]) for c in data["cases"]]!=[
                (n,b,120000+2*n+b+r) for n,b,r in grid]:
            raise ValueError("Incomplete grid")
        for c in data["cases"]:
            print(*summary(c))
    else:
        if path.exists():
            raise FileExistsError(path)
        import exact11,exact12
        for name in METHODS:
            if create([[2,-1],[3,4]],64,name)([5,6],[-2,1])!=([4,39],[-5,-2]):
                raise ArithmeticError(name)
        data = dict(python=platform.python_version(),cpu=platform.processor(),system=platform.system(),
                    gmp=exact12.gmp()[2],blas_threads=exact11.mkl()[2].MKL_Get_Max_Threads(),
                    units="ns [build,apply1,apply2,apply3,release]",cases=[])
        for n,b,r in grid:
            c = trial(n,b,r)
            data["cases"].append(c)
            path.write_text(json.dumps(data,indent=1)+"\n")
            print(*summary(c),flush=True)
