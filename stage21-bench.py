"""Matched dense trials. A = Stage 20, B = Stage 18 Toom, C = FLINT, D = Stage 21."""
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
            yield shape,210500+100*rep+GRID.index(shape),order


def trial(shape,seed,order,inputs=base.inputs):
    import flint17
    import select21
    import select20
    import select18
    a,pairs,expected = inputs(*shape,seed)
    results = {}
    for key in order:
        gc.collect()
        ticks = [timer()]
        if key=="C":
            name,plan = "F4",flint17.Native(a,shape[1],4)
        elif key=="B":
            name,plan = select18.prepare(a,shape[1],uses=3,max_workers=4,toom=True)
        elif key=="A":
            name,plan = select20.prepare(a,shape[1],uses=3,max_workers=4)
        else:
            name,plan = select21.prepare(a,shape[1],uses=3,max_workers=4)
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
    for case in cases:
        for key,result in case["results"].items():
            if len(result["ns"])!=5 or any(type(x)!=int or x<=0 for x in result["ns"]):
                raise ValueError("Bad clock record")
            allowed = dict(A=("T22-4",),B=("T4",),C=("F4",),D=("T6x23-4",))
            if result["name"] not in allowed[key]:
                raise ValueError((key,result["name"]))
    print("side bits phase | median ms A B C D | paired ratios A/D B/D C/D (wins)")
    for shape in [*GRID,None]:
        runs = [case["results"] for case in cases if shape is None or tuple(case["shape"])==shape]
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
    import select21
    import flint17
    if path.exists():
        raise FileExistsError(path)
    if not select21._native():
        raise RuntimeError("Build the Stage 21 DLL first")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                gmp=select21.exact13.prev.gmp()[2],flint_sha256=flint17.DIGEST,cases=[])
    trial((192,3072,1,1),210490,"ABCD")
    for row in schedule():
        data["cases"].append(trial(*row))
        path.write_text(json.dumps(data,indent=1)+"\n")
    report(data)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage21-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
