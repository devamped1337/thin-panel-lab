"""Both native plans resident. New side, matrix and vectors. ABBA order."""
from operator import mul
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter_ns
import json
import sys


def trial(n,seed):
    from exact10 import prepare
    rng = Random(seed)
    def v():
        return [(rng.getrandbits(4095)|(1<<4095))*rng.choice((-1,1)) for _ in range(n)]
    a = [v() for _ in range(n)]
    methods = {"direct":prepare(a,4096,False),"group":prepare(a,4096,True)}
    rounds = []
    for reverse in (0,1,1,0):
        x,y = v(),v()
        target = tuple([sum(map(mul,row,w)) for row in a] for w in (x,y))
        times = {}
        for name in (reversed(methods) if reverse else methods):
            start = perf_counter_ns()
            got = methods[name](x,y)
            times[name] = perf_counter_ns()-start
            if got!=target:
                raise ArithmeticError((n,name))
            del got
        rounds.append(times)
    return dict(n=n,bits=4096,seed=seed,ns=rounds)


def report(row):
    rounds = row["ns"]
    if [list(t)[0] for t in rounds]!=["direct","group","group","direct"]:
        raise ValueError("Incomplete or unbalanced run")
    ratios = [t["direct"]/t["group"] for t in rounds]
    print(row["n"],"median",round(median(ratios),3),"range",
          round(min(ratios),3),round(max(ratios),3),"wins",sum(r>1 for r in ratios),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage10-repeat-local.json")
    grid = [(200,708193),(320,708194)]
    if "--report" in sys.argv:
        rows = json.loads(path.read_text())
        if [(r["n"],r["seed"],r["bits"]) for r in rows]!=[(n,s,4096) for n,s in grid]:
            raise ValueError("Unexpected case list")
        for row in rows:
            report(row)
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = []
        for n,seed in grid:
            row = trial(n,seed)
            rows.append(row)
            path.write_text(json.dumps(rows,indent=1)+"\n")
            report(row)
