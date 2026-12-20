"""Paired full-width trials. A Stage 22, B seven-way, C FLINT, D eight-way."""
import ctypes
import gc
from importlib import import_module
import json
from operator import mul
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns as timer

previous = import_module("stage22-bench")
GRID = previous.GRID


def schedule(long):
    for rep,order in enumerate(previous.ORDERS[:4] if long else previous.ORDERS):
        grid = [(320,4096,1,1)] if long else GRID
        for shape in (grid[::-1] if rep%2 else grid):
            yield shape,(231500 if long else 230500)+100*rep+GRID.index(shape),order


def trial(shape,seed,order,uses):
    import flint17
    import select22
    import select23
    a,pairs,expected = previous.base.inputs(*shape,seed)
    n,bits = shape[:2]
    rng = Random(seed+1000000)
    def column():
        return [rng.choice((-1,1))*((1<<(bits-1))|rng.getrandbits(bits-1)) for _ in range(n)]
    for _ in range(3,uses):
        pair = (column(),column())
        pairs.append(pair)
        expected.append(tuple([sum(map(mul,row,col)) for row in a] for col in pair))
    results = {}
    for key in order:
        gc.collect()
        ticks = [timer()]
        if key=="C":
            name,plan = "F4",flint17.Native(a,shape[1],4)
        elif key=="A":
            name,plan = select22.prepare(a,bits,uses=uses,max_workers=4)
        else:
            name,plan = select23.prepare(a,bits,uses=uses,max_workers=4,split=7 if key=="B" else 8)
        ticks.append(timer())
        outputs,build = [],[]
        if key!="C":
            plan._run = previous.timed_workers(plan._run,build)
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
    uses = data["uses"]
    if uses not in (3,12) or [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=list(schedule(uses==12)):
        raise ValueError("Incomplete or reordered grid")
    for case in cases:
        n,bits = case["shape"][:2]
        w = (bits+8)//8
        for key,r in case["results"].items():
            if len(r["ns"])!=uses+2 or any(type(x)!=int or x<=0 for x in r["ns"]):
                raise ValueError("Bad clock record")
            if key=="C":
                if (r["name"],r["cache_bytes"],r["build_ns"])!=("F4",0,0):
                    raise ValueError("Invalid FLINT run")
                continue
            d = {"A":6,"B":7,"D":8}[key]
            t = 8*w//(d*23)+1
            skip = d*t-8*w//23-1 if d>6 else 0
            size = n*n*(3*((2*d-1)*t-skip)+4*d-12)
            if (r["name"],r["cache_bytes"])!=(f"P{d}x23-4",size) or not 0<r["build_ns"]<r["ns"][1]:
                raise ValueError("Invalid cache or route")
    print("side phase | median milliseconds A B C D | A/B A/D C/A, ratios >1 favour denominator")
    for shape in ([GRID[2]] if uses==12 else GRID+[None]):
        runs = [c["results"] for c in cases if shape is None or tuple(c["shape"])==shape]
        for phase in ("batch","build","start","later","repeat_mean"):
            def values(m):
                v = [r[m]["ns"] for r in runs]
                if phase=="build":
                    return [r[m]["build_ns"] for r in runs]
                if phase=="later":
                    return [x for row in v for x in row[2:-1]]
                if phase=="repeat_mean":
                    return [sum(row[2:-1])/(uses-1) for row in v]
                return [sum(row[:2] if phase=="start" else row) for row in v]
            def ratio(m,k):
                v = [a/b for a,b in zip(values(m),values(k))]
                return f"{median(v):.3f}({sum(x>1 for x in v)}/{len(v)})"
            print(shape[0] if shape else "all",phase,
                  *(round(median(values(m))/1e6,3) for m in "ABCD"),
                  ratio("A","B"),ratio("A","D"),ratio("C","A") if phase!="build" else "-")


def main(path,long):
    import select23
    import flint17
    if path.exists():
        raise FileExistsError(path)
    if not select23._native():
        raise RuntimeError("Build the Stage 23 DLL first")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                gmp=select23.exact13.prev.gmp()[2],flint_sha256=flint17.DIGEST,
                uses=12 if long else 3,cases=[])
    trial((192,3072,1,1),230490,"ABCD",3)
    for row in schedule(long):
        data["cases"].append(trial(*row,data["uses"]))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage23-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path,"--long" in sys.argv)
