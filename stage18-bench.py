"""Matched three-use batches, rotating all six method orders on primary cases."""
import gc
from importlib import import_module
from itertools import permutations
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns as timer

base = import_module("stage15-bench")
GRID = [s for s in base.GRID if s[2]!=s[3] or s[0]==160 or s==(256,4096,1,1)]
CONTROLS = [(200,1024,16,16),(256,4096,16,16),(200,1024,1,1)]
EXTRA = [(192,3072,1,1),(320,4096,1,1)]


def schedule(extra):
    for rep,order in enumerate(permutations("ABC")):
        grid = EXTRA if extra else GRID + (CONTROLS if rep in (0,5) else [])
        for shape in (grid[::-1] if rep%2 else grid):
            yield shape,182000+100*rep+(GRID+CONTROLS+EXTRA).index(shape),"".join(order)


def trial(shape,seed,order):
    import flint17
    import select17
    import select18
    a,pairs,expected = base.inputs(*shape,seed)
    results = {}
    for key in order:
        gc.collect()
        ticks = [timer()]
        if key=="B":
            name,plan = "F4",flint17.Native(a,shape[1],4)
        elif key=="C":
            name,plan = select18.prepare(a,shape[1],uses=3,max_workers=4,toom=True)
        else:
            name,plan = select17.prepare(a,shape[1],uses=3,max_workers=4)
        ticks.append(timer())
        outputs = []
        try:
            for x,y in pairs:
                outputs.append(plan(x,y))
                ticks.append(timer())
            name = getattr(plan,"last",name)
        finally:
            plan.close()
            del plan
        ticks.append(timer())
        if outputs!=expected:
            raise ArithmeticError((key,seed))
        del outputs
        results[key] = dict(name=name,ns=[b-a for a,b in zip(ticks,ticks[1:])])
    return dict(shape=shape,seed=seed,results=results)


def report(data):
    cases = data["cases"]
    if [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=list(schedule(data["extra"])):
        raise ValueError("Incomplete or reordered grid")
    print("n bits matrixStep panelStep route | total ms A B C | A/C B/C (wins) | later ms A B C | later ratios A/C B/C")
    for shape in (EXTRA if data["extra"] else GRID+CONTROLS):
        runs = [c["results"] for c in cases if tuple(c["shape"])==shape]
        def cost(run,m):
            slots = run[m]["ns"]
            if len(slots)!=5 or min(slots)<=0:
                raise ValueError("Invalid record")
            return sum(slots)
        def ratio(m,later=False):
            if later:
                v = [r[m]["ns"][i]/r["C"]["ns"][i] for r in runs for i in (2,3)]
            else:
                v = [cost(r,m)/cost(r,"C") for r in runs]
            return f"{median(v):.3f}({sum(x>1 for x in v)}/{len(v)})"
        print(*shape,runs[0]["C"]["name"],
              *(round(median(cost(r,m) for r in runs)/1e6,2) for m in "ABC"),
              ratio("A"),ratio("B"),
              *(round(median(x for r in runs for x in r[m]["ns"][2:4])/1e6,3) for m in "ABC"),ratio("A",True),ratio("B",True))


def main(path,extra):
    import select18
    import flint17
    if path.exists():
        raise FileExistsError(path)
    if not select18._native():
        raise RuntimeError("Build the Stage 18 DLL first")
    data = dict(extra=extra,python=platform.python_version(),cpu=platform.processor(),
                gmp=select18.exact13.prev.gmp()[2],flint_sha256=flint17.DIGEST,cases=[])
    for step in (16,1):
        trial((64,1024,step,step),181600+step,"ABC")
    for row in schedule(extra):
        data["cases"].append(trial(*row))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage18-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path,"--extra" in sys.argv)
