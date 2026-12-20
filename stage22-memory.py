"""Windows working set diagnostic, separate from the timing run."""
import ctypes as c
import json
from operator import mul
from pathlib import Path
from random import Random
import subprocess
import sys


class Counters(c.Structure):
    _fields_ = [("cb",c.c_uint32),("faults",c.c_uint32)] + [
        (key,c.c_size_t) for key in ("peak","resident","peak_paged","paged",
                                    "peak_nonpaged","nonpaged","pagefile",
                                    "peak_pagefile","private")]


def snapshot():
    kernel = c.WinDLL("kernel32",use_last_error=True)
    query = kernel.K32GetProcessMemoryInfo
    query.argtypes = (c.c_void_p,c.POINTER(Counters),c.c_uint32)
    info = Counters()
    info.cb = c.sizeof(info)
    if not query(c.c_void_p(-1),c.byref(info),info.cb):
        raise c.WinError(c.get_last_error())
    return dict(resident=info.resident,peak=info.peak,private=info.private)


def measure(stage,n,seed):
    # Same imported modules, backend and source data in separate processes.
    import select21
    import select22
    module = {21:select21,22:select22}[stage]
    if not module._native():
        raise RuntimeError("Missing DLL")
    select21.tables()
    select21.exact13.prev.mkl()
    rng = Random(seed)
    def row():
        return [rng.choice((-1,1))*((1<<4095)|rng.getrandbits(4095)) for _ in range(n)]
    a = [row() for _ in range(n)]
    x,y = row(),row()
    before = snapshot()
    _,p = module.prepare(a,4096,uses=3,max_workers=4)
    try:
        result = p(x,y)
        after = snapshot()
        cache = c.sizeof(p.toom[0])
        route = p.last
    finally:
        p.close()
    # Do reference work only after measuring the peak.
    expected = tuple([sum(map(mul,r,v)) for r in a] for v in (x,y))
    if result!=expected:
        raise ArithmeticError((stage,n))
    return dict(stage=stage,n=n,seed=seed,before=before,after=after,cache=cache,route=route)


GRID = [(21,256,222256),(22,256,222256),(22,512,222512),(21,512,222512)]


def run(path):
    if path.exists():
        raise FileExistsError(path)
    results = []
    for stage,n,seed in GRID:
        data = subprocess.check_output([sys.executable,"-B",str(Path(__file__).resolve()),
                                        "--child",str(stage),str(n),str(seed)],
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        results.append(json.loads(data))
    path.write_text(json.dumps(results,indent=1)+"\n")


def report(rows):
    if [(r["stage"],r["n"],r["seed"]) for r in rows]!=GRID:
        raise ValueError("Unexpected diagnostic schedule")
    print("stage side | matrix MiB | resident before / after | peak at after sample")
    for r in rows:
        stage = r["stage"]
        if r["cache"]!=r["n"]**2*{21:1364,22:1002}[stage] or (
                r["route"]!={21:"T6x23-4",22:"P6x23-4"}[stage]):
            raise ValueError("Unexpected layout")
        sizes = (r["cache"],r["before"]["resident"],r["after"]["resident"],r["after"]["peak"])
        print(stage,r["n"],*(round(x/2**20,2) for x in sizes))


if __name__=="__main__":
    if sys.argv[1]=="--child":
        print(json.dumps(measure(*map(int,sys.argv[2:]))))
    else:
        path = Path(sys.argv[1])
        if "--report" not in sys.argv:
            run(path)
        report(json.loads(path.read_text()))
