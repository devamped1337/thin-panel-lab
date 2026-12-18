"""Validate stored Stage 6 trials and print paired throughput factors."""
from pathlib import Path
from statistics import median
import argparse
import json
import math
from runpy import run_path
from four_layouts import counts as before
from tiled_four import counts as after

GRID = [(4,4,4),(4,5,6),(4,4,8),(6,6,6),(4,8,8),(8,8,8),(8,8,12)]


def check(cond,message):
    if not cond:
        raise ValueError(message)


def sizes():
    print("n  products  prep5/6  apply5/6  coreBytes5/6")
    for g in GRID:
        s = math.prod(g)
        t = s*sum(g)
        v,w = before(g),after(g)
        check(v["products"]==w["products"],"product count")
        print(2*s,w["products"],v["prepare_add"],w["prepare_add"],
              v["apply_add"],w["apply_add"],72*s*s+96*t,40*s*s+72*t)


def exact(doc):
    spec = run_path(str(Path(__file__).with_name("stage6-integers.py")))
    rows = doc["results"]
    check(doc["unit"]=="ns" and doc["slots"]==["prepare","apply","release"],"integer units")
    check([(tuple(r["radices"]),r["bits"]) for r in rows]==spec["GRID"],"integer grid")
    print("n bits  stage5 prep/apply/full  pair apply/full  direct apply/full  (wins/4)")
    for i,r in enumerate(rows):
        check(r["n"]==2*math.prod(r["radices"]) and r["seed"]==63811+i,"integer case")
        trials = r["rounds"]
        check([list(t) for t in trials]==list(spec["orders"]()),"integer order")
        for t in trials:
            for name,values in t.items():
                check(len(values)==3 and all(type(z)==int and z>=0 for z in values)
                      and values[1]>0 and (values[0]==0)==(name=="direct"),"integer timing")
        def speed(name,key):
            def elapsed(t):
                return sum(t) if key==2 else t[key]
            ratios = [elapsed(t[name])/elapsed(t["stage6"]) for t in trials]
            return f"{median(ratios):.4f}({sum(z>1 for z in ratios)})"
        print(r["n"],r["bits"],speed("stage5",0),
              *(speed(name,key) for name in ("stage5","pair","direct") for key in (1,2)))
        print("  median ms prep/apply/full",
              *("/".join(f"{median(f(t[name]) for t in trials)/1e6:.1f}"
                         for f in (lambda v:v[0],lambda v:v[1],sum)) for name in spec["METHODS"]))


def fp(doc,seed,widths):
    strip = seed==97100
    methods = {84900:["stage6","build5","build6"],97100:["stage6","strip","buildStrip"],
               115400:["strip","build5","buildStrip"]}[seed]
    print("FP run",seed,widths)
    rows = doc["results"]
    check(doc["methods"]==["direct","intelJit","stage5"]+methods
          and doc["library"]["threads"]==1 and doc["frequency"]>0,"FP metadata")
    expected = {(g,w,seed+100*p+10*i+w) for i,g in enumerate(GRID) for p in (0,1) for w in widths}
    check(len(rows)==len(expected) and {(tuple(r["radices"]),r["width"],r["seed"]) for r in rows}
          ==expected,"FP coverage")
    scores = {w:[] for w in widths}
    if strip:
        pairs = [(2,4),(3,4),(0,4),(1,4)]
        labels = ["stage5/strip","tiled/strip","direct/strip","intel/strip"]
    else:
        pairs = [(2,3),(4,5),(0,3),(1,3)]
        labels = ["stage5/apply6","build5/build6","direct/apply6","intel/apply6"]
    for r in rows:
        check(r["n"]==2*math.prod(r["radices"]),"FP dimensions")
        check(len(r["rounds"])==6 and all(len(t)==6 and all(type(z)==int and z>0 for z in t)
              for t in r["rounds"]+[r["reps"]]),"FP timings")
        for tag in ("normal","reused","stress"):
            e = r[tag]
            check(len(e)==6 and all(math.isfinite(x) and x>=0 for x in e)
                  and (e[3]==e[4]==e[5] if strip else e[2:4]==e[4:6]) and (tag=="stress" or max(e)<=1e-10),"FP error")
        elapsed = [[ticks/rep for ticks,rep in zip(t,r["reps"])] for t in r["rounds"]]
        scores[r["width"]].append([median(t[i]/t[j] for t in elapsed)
                                   for i,j in pairs])
    for w,points in scores.items():
        print("width",w)
        for label,col in zip(labels,zip(*points)):
            print(f"  {label} {median(col):.5f}x [{min(col):.4f},{max(col):.4f}] wins {sum(x>1 for x in col)}/14, inverse median {median(1/x for x in col):.3f}")
    for tag in ("normal","reused","stress"):
        print(tag,"max",*[f"{max(r[tag][j] for r in rows):.5g}" for j in range(4)])


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--int",dest="integer",type=Path,default=Path("stage6-int.json"))
    p.add_argument("--fp",type=Path,default=Path("stage6-fp.json"))
    p.add_argument("--strip2",type=Path,default=Path("stage6-strip2.json"))
    p.add_argument("--strip8",type=Path,default=Path("stage6-strip.json"))
    p.add_argument("--final",type=Path,default=Path("stage6-final.json"))
    args = p.parse_args()
    sizes()
    exact(json.loads(args.integer.read_text()))
    fp(json.loads(args.fp.read_text()),84900,(2,8))
    fp(json.loads(args.strip2.read_text()),97100,(2,))
    fp(json.loads(args.strip8.read_text()),97100,(8,))
    fp(json.loads(args.final.read_text()),115400,(2,8))
