"""Both native plans resident. New side, matrix and vectors. ABBA order."""
from operator import mul
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter_ns
import json
import sys


def trial(n,bits,seed):
    from exact11 import prepare
    rng = Random(seed)
    def v():
        return [(rng.getrandbits((bits-1))|(1<<(bits-1)))*rng.choice((-1,1)) for _ in range(n)]
    a = [v() for _ in range(n)]
    methods = {"openssl":prepare(a,bits,"openssl"),"split":prepare(a,bits,"split")}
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
    return dict(n=n,bits=bits,seed=seed,ns=rounds)


def report(row):
    rounds = row["ns"]
    if [list(t)[0] for t in rounds]!=["openssl","split","split","openssl"]:
        raise ValueError("Incomplete or unbalanced run")
    ratios = [t["openssl"]/t["split"] for t in rounds]
    print(row["n"],row["bits"],"median",round(median(ratios),3),"range",
          round(min(ratios),3),round(max(ratios),3),"wins",sum(r>1 for r in ratios),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage11-repeat-local.json")
    grid = [(200,1024,738901),(320,1024,738902),(200,4096,738903)]
    if "--report" in sys.argv:
        rows = json.loads(path.read_text())
        if [(r["n"],r["seed"],r["bits"]) for r in rows]!=[(n,s,b) for n,b,s in grid]:
            raise ValueError("Unexpected case list")
        for row in rows:
            report(row)
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = []
        for n,bits,seed in grid:
            row = trial(n,bits,seed)
            rows.append(row)
            path.write_text(json.dumps(rows,indent=1)+"\n")
            report(row)
