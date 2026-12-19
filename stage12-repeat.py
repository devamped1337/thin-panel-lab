"""Paired fresh inputs for 1, 4 and 8 workers. All plans resident."""
import json
from operator import mul
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from runpy import run_path
import sys

GRID = [(200,1024,1,681701),(320,1024,1,681702),(200,4096,2,681703)]
WORKERS = (1,4,8)


def trial(n,bits,depth,seed):
    from exact12 import GMP,prepare
    inputs = run_path(str(Path(__file__).with_name("stage12-bench.py")))["inputs"]
    a,vectors = inputs(n,bits,seed,4)
    # Both methods receive exactly the same thread budget and unmeasured warm-up.
    plans = {w:{"G":GMP(a,bits,w),"D":prepare(a,bits,depth,w)} for w in WORKERS}
    zero = [0]*n
    for pair in plans.values():
        for f in pair.values():
            if f(zero,zero)!=(zero,zero):
                raise ArithmeticError("warmup")
    rounds = []
    for i,(x,y) in enumerate(vectors):
        ref = tuple([sum(map(mul,row,z)) for row in a] for z in (x,y))
        order = WORKERS[i%3:]+WORKERS[:i%3]
        row = {}
        for w in order:
            times = {}
            for m in ("GD" if i in (0,3) else "DG"):
                start = perf_counter_ns()
                got = plans[w][m](x,y)
                times[m] = perf_counter_ns()-start
                if got!=ref:
                    raise ArithmeticError((n,bits,i,w,m))
                del got
            row[str(w)] = times
        rounds.append(row)
    for pair in plans.values():
        for f in pair.values():
            f.close()
    return dict(n=n,bits=bits,depth=depth,seed=seed,ns=rounds)


def summary(c):
    for w in WORKERS:
        rows = [row[str(w)] for row in c["ns"]]
        if [list(t)[0] for t in rows]!=list("GDDG"):
            raise ValueError("Unexpected order")
        ratios = [r["G"]/r["D"] for r in rows]
        print(c["n"],c["bits"],w,round(median(ratios),3),sum(r>1 for r in ratios),
              round(median(r["D"] for r in rows)/1e6,2),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage12-repeat-local.json")
    if "--report" in sys.argv:
        rows = json.loads(path.read_text())
        if [(c["n"],c["bits"],c["depth"],c["seed"]) for c in rows]!=GRID:
            raise ValueError("Unexpected grid")
        for c in rows:
            summary(c)
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = []
        for params in GRID:
            row = trial(*params)
            rows.append(row)
            path.write_text(json.dumps(rows,indent=1)+"\n")
            summary(row)
