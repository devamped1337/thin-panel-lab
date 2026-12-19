"""Evaluate a frozen policy against measured alternatives. No fitting here."""
from pathlib import Path
from statistics import median
import json
from select13 import choose,NAMES

data = json.loads(Path(__file__).with_name("stage13-hold.json").read_text())
grid = [(48,256),(96,1024),(200,1024),(320,1024),(192,2048),(200,4096),(256,4096)]
if [(c["n"],c["bits"],c["seed"]) for c in data["cases"]]!=[
        (n,b,138000+2*n+b+rep) for rep in range(2) for n,b in (grid if not rep else reversed(grid))]:
    raise ValueError("Unexpected holdout cases")


def cost(row,name,uses):
    a,b,c,d,e = row[name]
    if uses==0:
        return median([b,c,d])
    return a+b+e+(c+d if uses==3 else 0)


def results(uses):
    records = []
    for case in data["cases"]:
        row = case["ns"]
        n,b = case["n"],case["bits"]
        name = choose(n,b,uses)
        t = cost(row,name,uses)
        best = min(cost(row,m,uses) for m in NAMES)
        flint = min(cost(row,m,uses) for m in ("F1","F4"))
        records.append((name,t/best,flint/t,cost(row,"old",uses)/t))
    return records


if __name__=="__main__":
    for uses in (1,3):
        r = results(uses)
        print(uses,"calls",sum(x[1]==1 for x in r),"best",
              "regret median/max",round(median(x[1] for x in r),3),round(max(x[1] for x in r),3),
              "wins vs FLINT / Stage12",sum(x[2]>1 for x in r),sum(x[3]>1 for x in r))
    for case in data["cases"]:
        row = case["ns"]
        print(case["seed"],choose(case["n"],case["bits"],1),choose(case["n"],case["bits"],3),
              *(round(cost(row,"old",u)/cost(row,"D14",u),3) for u in (0,1)))
