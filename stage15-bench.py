"""Matched three-use trial. Raw nanoseconds include prepare, calls and release."""
import gc
import json
from operator import mul
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns as timer


# Every k-th component is large before an independent shuffle of each row.
GRID = [(n,b,a,v) for n,b in [(200,1024),(256,4096)]
        for a,v in [(16,16),(1,1),(16,1),(1,16)]]
GRID += [(160,1536,4,4),(160,1536,2,2)]


def inputs(n,bits,a,v,seed):
    rng = Random(seed)
    def vector(step):
        z = []
        for j in range(n):
            k = 32 if j%step else bits
            z.append(rng.choice((-1,1))*((1<<(k-1))|rng.getrandbits(k-1)))
        rng.shuffle(z)
        return z
    matrix = [vector(a) for _ in range(n)]
    pairs = [(vector(v),vector(v)) for _ in range(3)]
    expected = [tuple([sum(map(mul,r,c)) for r in matrix] for c in pair) for pair in pairs]
    return matrix,pairs,expected


def measure(method,matrix,bits,pairs,expected):
    import exact13
    import select13
    import select15
    gc.collect()
    times = [timer()]
    if method=="F":
        plan = exact13.flint_prepare(matrix)
        name = "F4"
    elif method=="G":
        plan = exact13.prev.GMP(matrix,bits,4)
        name = "G4"
    else:
        name,plan = (select13 if method=="A" else select15).prepare(matrix,bits,3,4)
    times.append(timer())
    results = []
    try:
        for x,y in pairs:
            results.append(plan(x,y))
            times.append(timer())
        name = getattr(plan,"last",name)
    finally:
        if method!="F":
            plan.close()
        del plan
    times.append(timer())
    if results!=expected:
        raise ArithmeticError((method,bits))
    return {"path":name,"ns":[y-x for x,y in zip(times,times[1:])]}


def trial(shape,seed,order):
    a,pairs,expected = inputs(*shape,seed)
    rows = {m:measure(m,a,shape[1],pairs,expected) for m in order}
    return dict(shape=shape,seed=seed,methods=rows)


def report(data):
    if len(data["cases"])!=2*len(GRID):
        raise ValueError("Incomplete run")
    groups = {}
    for i,c in enumerate(data["cases"]):
        j = i if i<len(GRID) else 2*len(GRID)-1-i
        if tuple(c["shape"])!=GRID[j] or c["seed"]!=153700+100*(i//len(GRID))+j:
            raise ValueError("Unexpected shape or seed")
        if set(c["methods"])!=set("ABFG") or any(
                len(r["ns"])!=5 or min(r["ns"])<=0 for r in c["methods"].values()):
            raise ValueError("Invalid timing")
        groups.setdefault(tuple(c["shape"]),[]).append(c["methods"])
    print("n bits matrixStep vectorStep new | total ms A B F G | paired A/B F/B G/B (wins) | warm ms A B F G")
    for key,runs in groups.items():
        def cost(row,m):
            return sum(row[m]["ns"])
        def ratio(m):
            v = [cost(r,m)/cost(r,"B") for r in runs]
            return f"{median(v):.2f}({sum(x>1 for x in v)})"
        print(*key,runs[0]["B"]["path"],
              *(round(median(cost(r,m) for r in runs)/1e6,2) for m in "ABFG"),
              *(ratio(m) for m in "AFG"),
              *(round(median(x for r in runs for x in r[m]["ns"][2:4])/1e6,2) for m in "ABFG"))


def main(path):
    import exact13
    import select15
    if path.exists():
        raise FileExistsError(path)
    if not select15._native():
        raise RuntimeError("Build the Stage 15 adapter first")
    ft = exact13.flint_module()
    ft.ctx.threads = 4
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                flint=ft.__FLINT_VERSION__,gmp=exact13.prev.gmp()[2],cases=[])
    for step in (1,16):
        trial((24,512,step,step),151000+step,"ABFG")
    for rep in range(2):
        for i in (range(len(GRID)) if not rep else reversed(range(len(GRID)))):
            order = ["ABGF","BFAG","GFBA","FGAB"][i%4]
            c = trial(GRID[i],153700+rep*100+i,order[::-1] if rep else order)
            data["cases"].append(c)
            path.write_text(json.dumps(data,indent=1)+"\n")
            print(c["seed"],c["shape"],c["methods"]["B"]["path"],flush=True)
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage15-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
