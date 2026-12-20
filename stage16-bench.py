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
PRIMARY = [s for s in base.GRID if s[0]!=160 and s[2]==s[3]]
OTHER = [s for s in base.GRID if s not in PRIMARY]


def schedule():
    for rep,order in enumerate(permutations("ABC")):
        grid = PRIMARY + (OTHER if rep in (0,5) else [])
        for shape in (grid[::-1] if rep%2 else grid):
            yield shape,161000+100*rep+base.GRID.index(shape),"".join(order)


def trial(shape,seed,order):
    import select13
    import select15
    import select16
    modules = dict(A=select13,B=select15,C=select16)
    a,pairs,expected = base.inputs(*shape,seed)
    results = {}
    for key in order:
        prepare = modules[key].prepare
        gc.collect()
        ticks = [timer()]
        name,plan = prepare(a,shape[1],uses=3,max_workers=4)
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
    if [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=list(schedule()):
        raise ValueError("Incomplete or reordered grid")
    print("n bits matrixStep panelStep route | total ms A B C | A/C B/C (wins) | later ms A B C")
    for shape in PRIMARY+OTHER:
        runs = [c["results"] for c in cases if tuple(c["shape"])==shape]
        def cost(run,m):
            slots = run[m]["ns"]
            if len(slots)!=5 or min(slots)<=0:
                raise ValueError("Invalid record")
            return sum(slots)
        def ratio(m):
            v = [cost(r,m)/cost(r,"C") for r in runs]
            return f"{median(v):.3f}({sum(x>1 for x in v)}/{len(v)})"
        print(*shape,runs[0]["C"]["name"],
              *(round(median(cost(r,m) for r in runs)/1e6,2) for m in "ABC"),
              ratio("A"),ratio("B"),
              *(round(median(x for r in runs for x in r[m]["ns"][2:4])/1e6,2) for m in "ABC"))


def main(path):
    import select16
    if path.exists():
        raise FileExistsError(path)
    if not select16._native():
        raise RuntimeError("Build the Stage 16 DLL first")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                gmp=select16.exact13.prev.gmp()[2],cases=[])
    for step in (16,1):
        trial((48,1024,step,step),160600+step,"ABC")
    for row in schedule():
        data["cases"].append(trial(*row))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage16-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
