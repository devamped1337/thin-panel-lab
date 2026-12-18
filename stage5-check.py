"""Replay Stage 5 from the three timing files. Run with python -B stage5-check.py."""
import argparse
from itertools import permutations
import json
import math
from pathlib import Path
from statistics import median
from four_layouts import counts

SHAPES=[(4,4,4),(4,5,6),(4,4,8),(6,6,6),(4,8,8),(8,8,8),(8,8,12)]
GRID=[(128,64),(256,64),(256,512),(256,2048),(256,4096),(432,512),(432,2048)]
ORDER=list(permutations(("direct","pair","four")))


def require(test,label):
    if not test:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def exact(doc,grid):
    rows=doc["results"]
    require(doc["unit"]=="ns" and doc["slots"]==["prepare","apply","release"],"units")
    require([(r["n"],r["bits"]) for r in rows]==grid,"integer grid")
    for r in rows:
        n=r["n"]
        require(tuple(r["radices"]) in SHAPES and counts(r["radices"])["n"]==n,"integer size")
        require([tuple(row) for row in r["rounds"]]==ORDER,"integer order")
        for row in r["rounds"]:
            for k,t in row.items():
                require(len(t)==3 and all(type(z)==int and z>=0 for z in t) and t[1]>0
                        and (k=="direct")==bool(t[0]==0),"integer times")
        def speed(base,full):
            def elapsed(t):
                return sum(t) if full else t[1]
            ratios=[elapsed(row[base])/elapsed(row["four"]) for row in r["rounds"]]
            return f"{median(ratios):.5f} ({sum(z>1 for z in ratios)}/6)"
        print(n,r["bits"],*[speed(k,f) for k in ("direct","pair") for f in (False,True)])
        print("  median ms (apply/full)",*[f"{median(p[k][1] for p in r['rounds'])/1e6:.2f}/"
              f"{median(sum(p[k]) for p in r['rounds'])/1e6:.2f}" for k in ORDER[0]])


def floating(doc):
    require(doc["methods"]==["direct","intelJit","four","makeFour"] and
            doc["library"]["threads"]==1 and doc["frequency"]>0,"FP environment")
    rows=doc["results"]
    want={(tuple(g),w,75500+100*p+10*i+w) for i,g in enumerate(SHAPES)
          for w in (2,8) for p in (0,1)}
    require(len(rows)==len(want) and
            {(tuple(r["radices"]),r["width"],r["seed"]) for r in rows}==want,"FP grid")
    scores={2:[],8:[]}
    for r in rows:
        require(counts(r["radices"])["n"]==r["n"],"FP size")
        require(len(r["rounds"])==8 and all(len(t)==4 and all(type(x)==int and x>0 for x in t)
            for t in r["rounds"]+[r["reps"]]),"FP times")
        for tag in ("normal","stress"):
            err=r[tag]
            require(len(err)==4 and all(math.isfinite(z) and z>=0 for z in err) and
                    err[2]==err[3] and (tag=="stress" or max(err)<=1e-10),"FP errors")
        times=[[x/rep*1e6/doc["frequency"] for x,rep in zip(t,r["reps"])] for t in r["rounds"]]
        scores[r["width"]].append([median(t[i]/t[j] for t in times)
                                   for i,j in [(2,0),(2,1),(3,0),(3,1)]])
    for w,points in scores.items():
        print(w,"columns. Time factors relative to direct, Intel, rebuild/direct, rebuild/Intel")
        for col in zip(*points):
            print(f"  {median(col):.3f}x  range {min(col):.3f} to {max(col):.3f}, wins {sum(x<1 for x in col)}/14")
    for tag in ("normal","stress"):
        print(tag,"max errors",*[f"{max(r[tag][j] for r in rows):.6g}" for j in range(4)])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--int",dest="integer",type=Path,default=Path("stage5-integers.json"))
    p.add_argument("--extra",type=Path,default=Path("stage5-extra.json"))
    p.add_argument("--fp",type=Path,default=Path("stage5-isolated.json"))
    args=p.parse_args()
    print("n direct HK pair four prep-add apply-add")
    for bases in SHAPES:
        print(*counts(bases).values())
    print("Integer speedups vs direct cached/full then pair cached/full")
    exact(read(args.integer),GRID)
    exact(read(args.extra),[(432,4096)])
    floating(read(args.fp))
