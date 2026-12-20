"""Retest the conflicting four-worker result with six balanced orders."""
from itertools import permutations
from operator import mul
from pathlib import Path
from runpy import run_path
from statistics import median
import json
import sys

bench = run_path(str(Path(__file__).with_name("stage12-bench.py")))
orders = list(permutations(("G4","D1x4","D2x4")))


def run(i):
    # Fresh matrix and three fresh vector pairs per permutation.
    a,v = bench["inputs"](256,4096,918600+i,3)
    refs = [tuple([sum(map(mul,row,w)) for row in a] for w in v[0]),None,None]
    return {m:bench["measure"](a,v,4096,m,refs) for m in orders[i]}


def report(data):
    if list(map(tuple,data))!=orders:
        raise ValueError("Invalid timing order")
    for method in ("D1x4","D2x4"):
        for label,metric in (("reuse",lambda t:median(t[1:4])),("once",lambda t:t[0]+t[1]+t[4])):
            ratios = [metric(row["G4"])/metric(row[method]) for row in data]
            print(method,label,round(median(ratios),3),sum(r>1 for r in ratios),
                  round(min(ratios),3),round(max(ratios),3))


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage12-audit-local.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        if path.exists():
            raise FileExistsError(path)
        rows = []
        for i in range(6):
            rows.append(run(i))
            path.write_text(json.dumps(rows,indent=1)+"\n")
        report(rows)
