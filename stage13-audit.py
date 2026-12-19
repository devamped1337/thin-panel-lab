"""Give FLINT both operands already in fmpz_mat form. Time only its multiply."""
from operator import mul
from pathlib import Path
from runpy import run_path
from statistics import median
from time import perf_counter_ns
import json
import sys

GRID = [(200,1024,314159),(256,4096,271828)]


def trial(n,bits,seed):
    import exact13 as e
    ft = e.flint_module()
    make = run_path(str(Path(__file__).with_name("stage13-bench.py")))["inputs"]
    a,pairs = make(n,bits,seed,4)
    matrix = ft.fmpz_mat(a)
    plans = {w:e.prepare(a,bits,1,w) for w in (1,4)}
    records = []
    try:
        for i,(x,y) in enumerate(pairs):
            ref = tuple([sum(map(mul,r,z)) for r in a] for z in (x,y))
            panel = ft.fmpz_mat([[u,v] for u,v in zip(x,y)])
            times = {}
            for w in ((1,4) if i%2==0 else (4,1)):
                ft.ctx.threads = w
                if ft.ctx.threads!=w:
                    raise RuntimeError("FLINT thread setting")
                for name in ("FD" if i in (0,3) else "DF"):
                    if name=="F":
                        start = perf_counter_ns()
                        product = matrix*panel
                        elapsed = perf_counter_ns()-start
                        result = tuple(list(map(int,col)) for col in zip(*product.tolist()))
                        del product
                    else:
                        start = perf_counter_ns()
                        result = plans[w](x,y)
                        elapsed = perf_counter_ns()-start
                    if result!=ref:
                        raise ArithmeticError((name,w,i))
                    times[name+str(w)] = elapsed
                    del result
            records.append(times)
    finally:
        for plan in plans.values():
            plan.close()
        ft.ctx.threads = 1
    return dict(n=n,bits=bits,seed=seed,ns=records)


def report(c):
    if len(c["ns"])!=4:
        raise ValueError("Incomplete trials")
    for w in ("1","4"):
        f = [t["F"+w] for t in c["ns"]]
        d = [t["D"+w] for t in c["ns"]]
        ratios = [x/y for x,y in zip(f,d)]
        print(c["n"],c["bits"],w,round(median(f)/1e6,2),round(median(d)/1e6,2),
              round(median(ratios),3),sum(x>1 for x in ratios),flush=True)


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage13-audit-local.json")
    if "--report" in sys.argv:
        rows = json.loads(path.read_text())
        if [(r["n"],r["bits"],r["seed"]) for r in rows]!=GRID:
            raise ValueError("Wrong inputs")
        for row in rows:
            report(row)
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = []
        for params in GRID:
            rows.append(trial(*params))
            path.write_text(json.dumps(rows,indent=1)+"\n")
            report(rows[-1])
