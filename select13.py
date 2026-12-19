"""Frozen nearest-shape policy for 1 or 4 workers. No calibration during use."""
from functools import lru_cache
from math import log
from pathlib import Path
from statistics import median
import json

TRAIN = Path(__file__).with_name("stage13-train.json")
NAMES = ("D11","D14","D21","D24","G1","G4")


@lru_cache(None)
def profile():
    data = json.loads(TRAIN.read_text())
    if not data["fast"]:
        raise ValueError("Expected the CPython 3.12 calibration")
    groups = {}
    for c in data["cases"]:
        groups.setdefault((c["n"],c["bits"]),[]).append(c["ns"])
    return groups


def choose(n,bits,uses=1,max_workers=4,allow_gmp=True):
    if any(type(v)!=int for v in (n,bits,uses,max_workers)) or not (
            1<=n<=512 and 1<=bits<=4096 and uses>=1 and 1<=max_workers<=8):
        raise ValueError("Invalid side, bits, uses or worker cap")
    table = profile()
    key = min(table,key=lambda p:(log(n/p[0])**2+log(bits/p[1])**2,p))
    def cost(name):
        def estimate(row):
            setup,first,second,third,release = row[name]
            return setup+first+release+(uses-1)*median([second,third])
        return median(estimate(row) for row in table[key])
    candidates = [m for m in NAMES if int(m[-1])<=max_workers and (allow_gmp or m[0]=="D")]
    return min(candidates,key=cost)


def prepare(matrix,bits,uses=1,max_workers=4,allow_gmp=True):
    """Return (selected method name, callable). Call plan.close() on completion."""
    import exact13 as e
    n = len(matrix)
    name = choose(n,bits,uses,max_workers,allow_gmp)
    if name.startswith("G"):
        try:
            e.prev.gmp()
        except (OSError,AttributeError,ValueError):
            name = choose(n,bits,uses,max_workers,False)
        else:
            return name,e.prev.GMP(matrix,bits,int(name[-1]))
    return name,e.prepare(matrix,bits,int(name[1]),int(name[-1]))
