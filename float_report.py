"""Score the two evaluation runs, keeping direct and cross-precision comparisons separate."""
from statistics import median
from math import sqrt
from pathlib import Path
import csv
import json
from float_score import decode, fit, pick, require, WIDTHS
from panel_score import stats

FIELDS = ("intel", "jit", "sgemm", "direct", "fp64", "directVsIntel")
RUNS = ("test", "repeat")


def score(logs, profile, grid):
    require(all(v["cpu"] == profile["cpu"] for v in logs.values()))
    require(profile == fit(logs["train"], grid, profile["key"]))
    data = {m:decode(logs[m], grid, m) for m in RUNS}
    rows = []
    for w in WIDTHS:
        for n in grid["test"]:
            row = dict(w=w,n=n)
            for p, label in enumerate(("aligned","offset")):
                row[label] = pick(profile,n,w,p)
            row["changed"] = row["aligned"]!="direct" or row["offset"]!="direct"
            for m in RUNS:
                layouts = []
                for p in (0,1):
                    r, rounds = data[m][n,w,p]
                    require(r["changed"] == (pick(profile,n,w,p)!="direct"))
                    def ratio(a,b):
                        return median(t[a]/t[b] for t in rounds)
                    def intel(b):
                        return min(ratio(2,b),ratio(3,b)) if r["status"]==0 else ratio(3,b)
                    fixed = ratio(0,1)
                    layouts.append(dict(intel=intel(1),jit=ratio(2,1) if r["status"]==0 else None,
                                        sgemm=ratio(3,1),direct=fixed if r["changed"] else 1.0,
                                        fp64=ratio(4,1),directVsIntel=intel(0)))
                    row[m+("Offset" if p else "Aligned")] = intel(1)
                    row[m+("FixedOffset" if p else "FixedAligned")] = fixed
                for key in FIELDS:
                    x,y = [a[key] for a in layouts]
                    row[m+"_"+key] = sqrt(x*y) if None not in (x,y) else None
            for key in FIELDS:
                x,y = [row[m+"_"+key] for m in RUNS]
                row[key] = sqrt(x*y) if None not in (x,y) else None
            rows.append(row)
    return rows


def summarize(rows):
    out = {}
    for w in (*WIDTHS,"all"):
        group = [r for r in rows if r["w"]==w or w=="all"]
        keys = (*FIELDS,"test_intel","repeat_intel")
        item = {k:stats([r[k] for r in group if r[k] is not None]) for k in keys}
        item["changed"] = stats([r["direct"] for r in group if r["changed"]])
        item["bothRuns"] = sum(min(r["test_intel"],r["repeat_intel"])>1 for r in group)
        gaps = [max(v,1/v) for r in group for p in ("Aligned","Offset") if r[p.lower()]=="direct"
                for m in RUNS for v in [r[m+"Fixed"+p]]]
        item["nullMedianGap"] = median(gaps)-1 if gaps else None
        out[str(w)] = item
    return out


def report(logs, profile, grid, directory):
    rows = score(logs, profile, grid)
    summary = summarize(rows)
    with (directory/"scores.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with (directory/"summary.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
        f.write("\n")
    for w,s in summary.items():
        print(w,"vs faster Intel",s["intel"],"vs direct",s["direct"],"vs FP64",s["fp64"])


if __name__ == "__main__":
    from stage4 import GRID, signature
    root = Path(__file__).parent
    def read(name):
        return json.loads((root/("stage4-"+name+".json")).read_text())
    profile=read("profile")
    require(profile["key"] == signature(profile["cpu"]))
    logs={}
    for m in ("train", *RUNS):
        pieces=[read(m+"-"+str(i+1)) for i in range(3 if m=="train" else 4)]
        meta=[{k:v for k,v in x.items() if k!="results"} for x in pieces]
        require(all(x==meta[0] for x in meta))
        logs[m]=dict(meta[0],results=[r for x in pieces for r in x["results"]])
    rows=score(logs,profile,GRID)
    require(summarize(rows)==read("summary"))
    with (root/"stage4-scores.csv").open(newline="") as f:
        require(list(csv.DictReader(f))==[{k:str(v) if v is not None else "" for k,v in r.items()} for r in rows])
    print("Reconstructed the complete profile and all held-out results.")
