"""Warm adaptive vs Stage 14's explicit four-process FLINT control."""
from importlib import import_module
import json
from multiprocessing import get_context
from operator import mul
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

race = import_module("stage14-race")


def measure(case,seed,pipes):
    import select15
    n,bits,kind = case
    rng = Random(seed)
    def vector():
        v = []
        for i in range(n):
            k = bits if kind=="full" or i%16==0 else 32
            v.append(rng.choice((-1,1))*((1<<(k-1))|rng.getrandbits(k-1)))
        rng.shuffle(v)
        return v
    a = [vector() for _ in range(n)]
    for i,p in enumerate(pipes):
        p.send(("matrix",a[i*n//4:(i+1)*n//4]))
    for p in pipes:
        race.receive(p)
    name,plan = select15.prepare(a,bits,uses=5)
    if name!="adaptive":
        raise RuntimeError("Stage 15 unavailable")
    rounds = []
    try:
        for i,order in enumerate(["BP","BP","PB","PB","BP"]):
            x,y = vector(),vector()
            expected = tuple([sum(map(mul,row,v)) for row in a] for v in (x,y))
            row = {}
            for m in order:
                start = perf_counter_ns()
                if m=="B":
                    result = plan(x,y)
                else:
                    payload = ("panel",[[l,r] for l,r in zip(x,y)])
                    for p in pipes:
                        p.send(payload)
                    pieces = [race.receive(p) for p in pipes]
                    result = tuple(map(list,zip(*(pair for _,part in pieces for pair in part))))
                    row["Pmax"] = max(t for t,_ in pieces)
                    del pieces,payload
                row[m] = perf_counter_ns()-start
                if result!=expected:
                    raise ArithmeticError((case,seed,m,i))
                del result
            if i:
                rounds.append(row)
        return dict(case=case,seed=seed,path=plan.last,rounds=rounds)
    finally:
        plan.close()


def report(data):
    for case in race.CASES:
        group = [c for c in data["cases"] if tuple(c["case"])==case]
        rows = [r for c in group for r in c["rounds"]]
        if len(group)!=2 or len(rows)!=8:
            raise ValueError("Incomplete run")
        print(*case,group[0]["path"],*(round(median(r[k] for r in rows)/1e6,3)
              for k in ("B","P","Pmax")),*(round(median(r[k]/r["B"] for r in rows),3)
              for k in ("P","Pmax")),sum(r["B"]<r["P"] for r in rows))


def main(path):
    if path.exists():
        raise FileExistsError(path)
    ctx = get_context("spawn")
    workers,pipes = [],[]
    try:
        for _ in range(4):
            p,q = ctx.Pipe()
            worker = ctx.Process(target=race.child,args=(q,),daemon=True)
            worker.start()
            workers.append(worker)
            pipes.append(p)
            q.close()
        data = dict(flint=[race.receive(p) for p in pipes],units="ns",cases=[])
        for i,case in enumerate(race.CASES+race.CASES[::-1]):
            data["cases"].append(measure(case,155550+i,pipes))
            path.write_text(json.dumps(data,indent=1)+"\n")
        report(data)
    finally:
        for p in pipes:
            try:
                p.send(None)
            except OSError:
                pass
            p.close()
        for w in workers:
            w.join(5)
            if w.is_alive():
                w.terminate()
                w.join()


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage15-local-parallel.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        main(path)
