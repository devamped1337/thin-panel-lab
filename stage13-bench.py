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

GRID = [(32,256),(64,1024),(128,1024),(256,1024),(256,2048),(256,4096)]
HOLD = [(48,256),(96,1024),(200,1024),(320,1024),(192,2048),(200,4096),(256,4096)]
METHODS = ("F1","D14","G1","D24","F4","D11","G4","D21","old")


def create(matrix,bits,name):
    import exact13 as e
    if name=="old":
        return e.prev.prepare(matrix,bits,1,4)
    if name[0]=="G":
        return e.prev.GMP(matrix,bits,int(name[1]))
    if name[0]=="F":
        return e.flint_prepare(matrix)
    return e.prepare(matrix,bits,int(name[1]),int(name[2]))


def inputs(n,bits,seed,count):
    rng = random.Random(seed)
    def vec():
        return [(rng.getrandbits(bits-1)|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    a = [vec() for _ in range(n)]
    vectors = [(vec(),vec()) for _ in range(count)]
    return a,vectors


def measure(a,vectors,bits,name,targets):
    import exact13 as e
    if name[0]=="F":
        e.flint_module().ctx.threads = int(name[1])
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
        if name[0]=='F':
            e.flint_module().ctx.threads = 1


def cases(hold):
    grid = HOLD if hold else GRID
    for rep in range(2):
        for n,b in (grid if not rep else reversed(grid)):
            yield n,b,(138000 if hold else 130000)+n*2+b+rep,rep,grid.index((n,b))


def trial(n,bits,seed,rep,pos):
    a,vectors = inputs(n,bits,seed,3)
    targets = [tuple([sum(map(mul,row,v)) for row in a] for v in vectors[0]),None,None]
    order = METHODS[pos:]+METHODS[:pos]
    if rep:
        order = order[::-1]
    times = {name:measure(a,vectors,bits,name,targets) for name in order}
    return dict(n=n,bits=bits,seed=seed,ns=times)


def summary(case):
    t = case["ns"]
    if set(t)!=set(METHODS) or any(len(row)!=5 or min(row)<=0 for row in t.values()):
        raise ValueError("Invalid trial")
    def pair(name):
        a,b,c,d,e = t[name]
        return f"{median([b,c,d])/1e6:.2f}/{(a+b+e)/1e6:.2f}"
    print(case["n"],case["bits"],case["seed"],*(pair(m) for m in METHODS),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage13-local.json")
    hold = "--hold" in sys.argv
    if "--report" in sys.argv:
        data = json.loads(path.read_text())
        if [(c["n"],c["bits"],c["seed"]) for c in data["cases"]]!=[
                p[:3] for p in cases(hold)]:
            raise ValueError("Incomplete grid")
        for c in data["cases"]:
            summary(c)
    else:
        if path.exists():
            raise FileExistsError(path)
        import exact13 as e
        ft = e.flint_module()
        ft.ctx.threads = 1
        for name in METHODS:
            f = create([[2,-1],[3,4]],64,name)
            if f([5,6],[-2,1])!=([4,39],[-5,-2]):
                raise ArithmeticError(name)
            if hasattr(f,"close"):
                f.close()
        data = dict(python=platform.python_version(),cpu=platform.processor(),system=platform.system(),
                    gmp=e.prev.gmp()[2],flint=ft.__FLINT_VERSION__,wrapper=ft.__version__,
                    blas_threads=e.prev.mkl()[2].MKL_Get_Max_Threads(),fast=bool(e.adapter()),
                    units="ns [build,apply1,apply2,apply3,release]",cases=[])
        for args in cases(hold):
            row = trial(*args)
            data["cases"].append(row)
            path.write_text(json.dumps(data,indent=1)+"\n")
            summary(row)
