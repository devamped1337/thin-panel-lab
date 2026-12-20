"""Matched dense trials. A = Stage 21, B = Stage 20, C = FLINT, D = Stage 22."""
import ctypes
import gc
from importlib import import_module
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns as timer

base = import_module("stage15-bench")
GRID = [(192,3072,1,1),(256,4096,1,1),(320,4096,1,1),(257,3584,1,1)]
ORDERS = ("ABDC","BCAD","CDBA","DACB","CDBA","DACB","ABDC","BCAD")


def schedule():
    for rep,order in enumerate(ORDERS):
        for shape in (GRID[::-1] if rep%2 else GRID):
            yield shape,220500+100*rep+GRID.index(shape),order


def timed_workers(run,build):
    # All three dense plans create their matrix via the first _run.
    def measure(fn):
        if build:
            return run(fn)
        if fn.__name__!="build":
            raise RuntimeError("First worker task was not a matrix build")
        start = timer()
        run(fn)
        build.append(timer()-start)
    return measure


def trial(shape,seed,order,inputs=base.inputs):
    import flint17
    import select21
    import select20
    import select22
    a,pairs,expected = inputs(*shape,seed)
    results = {}
    for key in order:
        gc.collect()
        ticks = [timer()]
        if key=="C":
            name,plan = "F4",flint17.Native(a,shape[1],4)
        else:
            module = dict(A=select21,B=select20,D=select22)[key]
            name,plan = module.prepare(a,shape[1],uses=3,max_workers=4)
        ticks.append(timer())
        outputs,build = [],[]
        if key!="C":
            plan._run = timed_workers(plan._run,build)
        try:
            for x,y in pairs:
                outputs.append(plan(x,y))
                ticks.append(timer())
            name = getattr(plan,"last",name)
            size = 0 if key=="C" else ctypes.sizeof(plan.toom[0])
        finally:
            if key!="C":
                del plan._run
            plan.close()
            del plan
        ticks.append(timer())
        if outputs!=expected:
            raise ArithmeticError((key,seed))
        del outputs
        results[key] = dict(name=name,cache_bytes=size,build_ns=build[0] if build else 0,ns=[b-a for a,b in zip(ticks,ticks[1:])])
    return dict(shape=shape,seed=seed,results=results)


def report(data):
    cases = data["cases"]
    if [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=list(schedule()):
        raise ValueError("Incomplete or reordered grid")
    for case in cases:
        for key,result in case["results"].items():
            if len(result["ns"])!=5 or any(type(x)!=int or x<=0 for x in result["ns"]):
                raise ValueError("Bad clock record")
            allowed = dict(A=("T6x23-4",),B=("T22-4",),C=("F4",),D=("P6x23-4",))
            n,bits = case["shape"][:2]
            w = (bits+8)//8
            t,u = 8*w//138+1,8*w//66+1
            entry = dict(A=44*(t+1),B=12*u,C=0,D=33*t+12)[key]
            if result["cache_bytes"]!=n*n*entry:
                raise ValueError("Unexpected matrix size")
            if key!="C" and not 0<result["build_ns"]<result["ns"][1]:
                raise ValueError("Invalid build time")
            if result["name"] not in allowed[key]:
                raise ValueError((key,result["name"]))
    print("side bits phase | median ms A B C D | paired ratios A/D B/D C/D (wins)")
    for shape in [*GRID,None]:
        runs = [case["results"] for case in cases if shape is None or tuple(case["shape"])==shape]
        cache = [r["A"]["build_ns"]/r["D"]["build_ns"] for r in runs]
        print(shape[0] if shape else "all","build A B D",
              *(round(median(r[m]["build_ns"] for r in runs)/1e6,3) for m in "ABD"),
              f"A/D {median(cache):.3f}({sum(x>1 for x in cache)}/{len(cache)})")
        for phase in ("batch","start","later"):
            def values(m):
                v = [r[m]["ns"] for r in runs]
                if phase=="later":
                    return [x for row in v for x in row[2:4]]
                return [sum(row[:2] if phase=="start" else row) for row in v]
            def ratio(m):
                v = [a/b for a,b in zip(values(m),values("D"))]
                return f"{median(v):.3f}({sum(x>1 for x in v)}/{len(v)})"
            if shape is None:
                print("all",phase,*(ratio(m) for m in "ABC"))
            else:
                print(*shape[:2],phase,*(round(median(values(m))/1e6,3) for m in "ABCD"),
                      *(ratio(m) for m in "ABC"))


def main(path):
    import select22
    import flint17
    if path.exists():
        raise FileExistsError(path)
    if not select22._native():
        raise RuntimeError("Build the Stage 22 DLL first")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                gmp=select22.exact13.prev.gmp()[2],flint_sha256=flint17.DIGEST,cases=[])
    trial((192,3072,1,1),220490,"ABCD")
    for row in schedule():
        data["cases"].append(trial(*row))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage22-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
