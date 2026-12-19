"""End-to-end retest of the side 96 outlier including actual selection."""
from pathlib import Path
from operator import mul
from statistics import median
from time import perf_counter_ns
from runpy import run_path
import json
import sys


def run():
    import select13
    import exact13 as e
    inputs = run_path(str(Path(__file__).with_name("stage13-bench.py")))["inputs"]
    ft = e.flint_module()
    rows = []
    for i in range(8):
        a,pairs = inputs(96,1024,930800+i,3)
        ref = [tuple([sum(map(mul,r,z)) for r in a] for z in pair) for pair in pairs]
        order = ["auto","old","F1","F4"]
        j = i%4
        order = order[j:]+order[:j]
        if i>=4:
            order.reverse()
        times = {}
        for m in order:
            ft.ctx.threads = 4 if m=="F4" else 1
            start = perf_counter_ns()
            if m=="auto":
                selected,f = select13.prepare(a,1024,uses=3)
            elif m=="old":
                f = e.prev.prepare(a,1024,1,4)
            else:
                f = e.flint_prepare(a)
            results = [f(x,y) for x,y in pairs]
            if hasattr(f,"close"):
                f.close()
            del f
            times[m] = perf_counter_ns()-start
            if results!=ref:
                raise ArithmeticError((i,m))
            del results
        rows.append(dict(seed=930800+i,method=selected,ns=times))
    ft.ctx.threads = 1
    return rows


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage13-live-local.json")
    if "--report" in sys.argv:
        rows = json.loads(path.read_text())
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = run()
        path.write_text(json.dumps(rows,indent=1)+"\n")
    if [x["seed"] for x in rows]!=list(range(930800,930808)):
        raise ValueError("Wrong grid")
    print("auto ms",*[round(x["ns"]["auto"]/1e6,2) for x in rows])
    for name in ("old","FLINT"):
        ratios = [(min(t["F1"],t["F4"]) if name=="FLINT" else t[name])/t["auto"]
                  for t in [x["ns"] for x in rows]]
        print(name,sum(x>1 for x in ratios),round(median(ratios),3))
