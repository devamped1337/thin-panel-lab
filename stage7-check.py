"""Validate stored Stage 7 trials and print paired throughput factors."""
from pathlib import Path
from statistics import median
import argparse
import json
import math
from runpy import run_path
from tiled_four import counts as before
from aligned_four import counts as after

GRID = [(4,4,4),(5,5,4),(4,4,8),(6,6,6),(8,8,4),(8,8,8),(8,8,12)]


def check(cond,message):
    if not cond:
        raise ValueError(message)


def sizes():
    print("n old naive-merge new old-corr new-corr prep6/7 apply6/7")
    for g in GRID:
        m,_,c = g
        s = math.prod(g)
        v,w = before(g),after(g)
        new = 8*(s*(m+c)-m*c)
        check(w["products"]==5*s*s+new,"product count")
        check(v["apply_add"]+v["prepare_add"] ==
              w["apply_add"]+w["prepare_add"],
              "addition count")
        print(2*s,v["products"],v["products"]-16*s,w["products"],
              v["products"]-5*s*s,new,v["prepare_add"],w["prepare_add"],
              v["apply_add"],w["apply_add"])


def exact(doc,repeat=False):
    spec = run_path(str(Path(__file__).with_name("stage7-integers.py")))
    rows = doc["results"]
    check(doc["unit"]=="ns" and doc["slots"]==["prepare","apply","release"],"integer units")
    check([(tuple(r["radices"]),r["bits"]) for r in rows]==spec["FOLLOWUP" if repeat else "GRID"],"integer grid")
    print("n bits  stage6 prep/apply/full  pair apply/full  direct apply/full  (wins/4)")
    for i,r in enumerate(rows):
        check(r["n"]==2*math.prod(r["radices"]) and r["seed"]==(86720 if repeat else 71051)+i,"integer case")
        trials = r["rounds"]
        check([list(t) for t in trials]==list(spec["orders"](repeat)),"integer order")
        for t in trials:
            for name,values in t.items():
                check(len(values)==3 and all(type(z)==int and z>=0 for z in values)
                      and values[1]>0 and (values[0]==0)==(name=="direct"),"integer timing")
        def speed(name,key):
            def elapsed(t):
                return sum(t) if key==2 else t[key]
            ratios = [elapsed(t[name])/elapsed(t["stage7"]) for t in trials]
            return f"{median(ratios):.4f}({sum(z>1 for z in ratios)})"
        print(r["n"],r["bits"],speed("stage6",0),
              *(speed(name,key) for name in ("stage6","pair","direct") for key in (1,2)))
        print("  median ms prep/apply/full",
              *("/".join(f"{median(f(t[name]) for t in trials)/1e6:.1f}"
                         for f in (lambda v:v[0],lambda v:v[1],sum)) for name in spec["METHODS"]))


def fp(doc,seed,widths):
    methods = ["stage7","build6","build7"]
    print("FP run",seed,widths)
    rows = doc["results"]
    check(doc["methods"]==["direct","intelJit","stage6"]+methods
          and doc["library"]["threads"]==1 and doc["frequency"]>0,"FP metadata")
    expected = {(g,w,seed+100*p+10*i+w) for i,g in enumerate(GRID) for p in (0,1) for w in widths}
    check(len(rows)==len(expected) and {(tuple(r["radices"]),r["width"],r["seed"]) for r in rows}
          ==expected,"FP coverage")
    scores = {w:[] for w in widths}
    pairs = [(2,3),(4,5),(0,3),(1,3)]
    labels = ["stage6/apply7","build6/build7","direct/apply7","intel/apply7"]
    for r in rows:
        check(r["n"]==2*math.prod(r["radices"]),"FP dimensions")
        check(len(r["rounds"])==6 and all(len(t)==6 and all(type(z)==int and z>0 for z in t)
              for t in r["rounds"]+[r["reps"]]),"FP timings")
        for tag in ("normal","reused","stress"):
            e = r[tag]
            check(len(e)==6 and all(math.isfinite(x) and x>=0 for x in e)
                  and e[2:4]==e[4:6] and (tag=="stress" or max(e)<=1e-10),"FP error")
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
    p.add_argument("--int",dest="integer",type=Path,default=Path("stage7-int.json"))
    p.add_argument("--fp",type=Path,default=Path("stage7-fp.json"))
    p.add_argument("--repeat",type=Path,default=Path("stage7-repeat.json"))
    args = p.parse_args()
    sizes()
    first = json.loads(args.integer.read_text())
    exact(first)
    print("New seeds, changed order")
    repeat = json.loads(args.repeat.read_text())
    exact(repeat,True)
    print("Pooled full timings across both seeds")
    for case in repeat["results"]:
        key = case["n"],case["bits"]
        trials = [t for r in first["results"]+repeat["results"]
                  if (r["n"],r["bits"])==key for t in r["rounds"]]
        check(len(trials)==8,"pooled coverage")
        for method in ("direct","pair","stage6"):
            ratios = [sum(t[method])/sum(t["stage7"]) for t in trials]
            print(key,method,f"{median(ratios):.5f}x",sum(z>1 for z in ratios),"/8")
    fp(json.loads(args.fp.read_text()),133700,(2,8))
