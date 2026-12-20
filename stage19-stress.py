"""Separate diagnostic. Force many cuts with aligned, near-limit digits."""
from importlib import import_module
import json
from pathlib import Path
from random import Random
from statistics import median
import sys

bench = import_module("stage19-bench")
SHAPE = (256,4096,1,1)


def aligned(n,bits,a,v,seed):
    rng = Random(seed)
    # Stay just inside the negative half of each radix-2^22 digit.
    # 186 such digits fit. Random low bits keep individual inputs distinct.
    base = -sum(((1<<21)-1)<<(22*j) for j in range(186))
    def row():
        return [base+rng.getrandbits(128) for _ in range(n)]
    rows = [row() for _ in range(8)]
    pairs = [(row(),row()) for _ in range(3)]
    def product(vector):
        return [sum(x*y for x,y in zip(r,vector)) for r in rows]*(n//len(rows))
    expected = [(product(x),product(y)) for x,y in pairs]
    return rows*(n//len(rows)),pairs,expected


def run(path):
    if path.exists():
        raise FileExistsError(path)
    bench.trial(SHAPE,199010,"ABCD",aligned)
    cases = [bench.trial(SHAPE,199011+i,order,aligned) for i,order in enumerate(bench.ORDERS[:4])]
    path.write_text(json.dumps(cases,indent=1)+"\n")


def report(cases):
    if [(tuple(c["shape"]),c["seed"],"".join(c["results"])) for c in cases]!=[
            (SHAPE,199011+i,o) for i,o in enumerate(bench.ORDERS[:4])]:
        raise ValueError("Bad stress grid")
    for key in "ABCD":
        times = [sum(c["results"][key]["ns"]) for c in cases]
        ratios = [t/sum(c["results"]["D"]["ns"]) for t,c in zip(times,cases)]
        print(key,round(median(times)/1e6,3),round(median(ratios),3),sum(r>1 for r in ratios))


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage19-stress-local.json")
    if "--report" not in sys.argv:
        run(path)
    report(json.loads(path.read_text()))
