"""Matched three-call batches. A Stage 19, B Stage 18 Toom, C FLINT, D Stage 20."""
import gc
from importlib import import_module
import json
from operator import mul
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns as timer
from random import Random

old = import_module("stage19-bench")
stress = import_module("stage19-stress")
GRID = [("aligned",256,4096),("cluster",256,4096),("stride",192,3072),
        ("outliers",256,4096),("random",256,4096),("heavy",320,4096),("switch",256,4096)]


def panel(kind,n,bits,rng):
    def column():
        if kind=="random":
            return [rng.choice((-1,1))*((1<<(bits-1))|rng.getrandbits(bits-1)) for i in range(n)]
        if kind in ("cluster","outliers"):
            center = rng.choice((-1,1))*((1<<(bits-1))|rng.getrandbits(bits-2))
            z = [center+rng.getrandbits(128) for i in range(n)]
            if kind=="outliers":
                for i in rng.sample(range(n),n//32):
                    z[i] = rng.choice((-1,1))*((1<<(bits-1))|rng.getrandbits(bits-1))
            return z
        if kind=="stride":
            origin = rng.getrandbits(bits-256)
            return [origin+(rng.randrange(-(1<<191),1<<191)<<(bits-192)) for i in range(n)]
        if kind=="heavy":
            return [-sum(((1<<21)-1-rng.getrandbits(17))<<(22*j)
                         for j in range(bits//22)) for _ in range(n)]
        raise ValueError(kind)
    return column(),column()


def inputs(kind,n,bits,seed):
    if kind=="aligned":
        return stress.aligned(n,bits,1,1,seed)
    rng = Random(seed)
    a = [[rng.choice((-1,1))*((1<<(bits-1))|rng.getrandbits(bits-1))
          for _ in range(n)] for _ in range(n)]
    kinds = ("random","cluster","random") if kind=="switch" else (kind,)*3
    pairs = [panel(k,n,bits,rng) for k in kinds]
    expected = [tuple([sum(map(mul,row,col)) for row in a] for col in pair) for pair in pairs]
    return a,pairs,expected


def schedule():
    for i,order in enumerate(old.ORDERS[:4]):
        for shape in (GRID[::-1] if i%2 else GRID):
            yield shape,200500+i*100+GRID.index(shape),order


def trial(shape,seed,order):
    import flint17
    import select18
    import select19
    import select20
    a,pairs,expected = inputs(*shape,seed)
    results = {}
    for key in order:
        gc.collect()
        outputs,paths = [],[]
        ticks = [timer()]
        if key=="C":
            plan = flint17.Native(a,shape[2],4)
        elif key=="B":
            _,plan = select18.prepare(a,shape[2],3,4,toom=True)
        else:
            module = select19 if key=="A" else select20
            _,plan = module.prepare(a,shape[2],3,4)
        ticks.append(timer())
        try:
            for x,y in pairs:
                outputs.append(plan(x,y))
                paths.append("F4" if key=="C" else plan.last)
                ticks.append(timer())
        finally:
            plan.close()
            del plan
        ticks.append(timer())
        if outputs!=expected:
            raise ArithmeticError((key,seed))
        del outputs
        results[key] = dict(paths=paths,ns=[b-a for a,b in zip(ticks,ticks[1:])])
    return dict(shape=shape,seed=seed,results=results)


def report(data):
    cases = data["cases"]
    if [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=list(schedule()):
        raise ValueError("Incomplete or reordered grid")
    for case in cases:
        for key,result in case["results"].items():
            if len(result["ns"])!=5 or any(type(x)!=int or x<=0 for x in result["ns"]):
                raise ValueError("Bad clock record")
            paths = dict(A=["T22-4"]*3,B=["T4"]*3,C=["F4"]*3)
            if key in paths and result["paths"]!=paths[key]:
                raise ValueError((key,result["paths"]))
    print("shape phase | median ms A B C D | paired ratios A/D B/D C/D (wins)")
    for shape in GRID:
        runs = [case["results"] for case in cases if tuple(case["shape"])==shape]
        print(shape[0],sorted({tuple(r["D"]["paths"]) for r in runs}))
        for phase in ("batch","start","second","third"):
            def values(m):
                v = [r[m]["ns"] for r in runs]
                if phase=="batch":
                    return [sum(row) for row in v]
                if phase=="start":
                    return [sum(row[:2]) for row in v]
                return [row[2 if phase=="second" else 3] for row in v]
            def ratio(m):
                v = [a/b for a,b in zip(values(m),values("D"))]
                return f"{median(v):.3f}({sum(x>1 for x in v)}/{len(v)})"
            print(shape[0],phase,*(round(median(values(m))/1e6,3) for m in "ABCD"),
                  *(ratio(m) for m in "ABC"))


def main(path):
    import select19
    import flint17
    if path.exists():
        raise FileExistsError(path)
    if not select19._native():
        raise RuntimeError("Build the Stage 19 DLL first")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                gmp=select19.exact13.prev.gmp()[2],flint_sha256=flint17.DIGEST,cases=[])
    for kind in ("aligned","random"):
        trial((kind,256,4096),200401,"ABCD")
    for row in schedule():
        data["cases"].append(trial(*row))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage20-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
