"""Independent 14-row follow-up on fresh sizes. Leaves the main profile intact."""
from pathlib import Path
import argparse
import json
import subprocess
import tempfile
from statistics import median
from math import sqrt
from stage4 import CACHE, GRID, ROOT, HOST, generate, write
from panel_score import require, stats

SIZES = [74, 94, 112, 131, 151, 170, 189, 208, 227, 246, 282, 332, 385, 435, 486, 537, 588, 641, 691, 742, 806, 883, 960, 1036, 1113, 1190, 1267, 1345, 1420, 1497]
WIDTHS = (4,8)
PROFILE = {"choices":{str(w):[["alternate","alternate"] for _ in range(3)] for w in WIDTHS}}


def score(data):
    require(data["library"]["threads"] == 1 and data["library"]["layer"]=="sequential")
    require(len(data["results"])==120)
    seen = {}
    for ix,r in enumerate(data["results"]):
        i,j = divmod(ix,4)
        n,w,skew = SIZES[i*7%30], WIDTHS[(i+j//2)%2], (i+j//2+j%2)%2
        require((r["n"],r["w"],r["seed"])==(n,w,910403+w*20000+n))
        require(r["phase"]==([4,12,28] if skew else [0,0,0]))
        require(r["changed"] and r["status"]==0 and len(r["ticks"])==100)
        require(sorted(r["order"])==list(range(10)) and all(x>0 for x in r["ticks"]))
        require(len(r["errors"])==5 and max(r["errors"])<1e-5 and r["errors"][4]==0)
        times=[]
        for block,code in enumerate(r["order"]):
            seq=[(code+x)%5 for x in range(5)]
            if code>=5:
                seq.reverse()
            ticks=r["ticks"][10*block:10*block+10]
            times.append({m:ticks[k]+ticks[9-k] for k,m in enumerate(seq)})
        def ratio(a,b):
            return median(t[a]/t[b] for t in times)
        def intel(b):
            return min(ratio(2,b),ratio(3,b))
        seen[n,w,skew]=(ratio(0,1),intel(1),intel(0))
    result={}
    for w in WIDTHS:
        result[w]={}
        for k,label in enumerate(["vsDirect","vsIntel","directVsIntel"]):
            result[w][label]=stats([sqrt(seen[n,w,0][k]*seen[n,w,1][k]) for n in SIZES])
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("check","run","build"))
    p.add_argument("--out",type=Path)
    p.add_argument("--sizes",nargs="+",type=int)
    args=p.parse_args()
    previous=json.loads((ROOT/"stage1-grid.json").read_text())["sizes"]+GRID["train"]+GRID["test"]
    require(len(set(SIZES))==30 and set(SIZES).isdisjoint(previous))
    if args.action=="check":
        data=json.loads((ROOT/"stage4-narrow.json").read_text())
    else:
        if not args.out or args.out.exists():
            p.error("Choose a new --out path")
        CACHE.mkdir(parents=True,exist_ok=True)
        if args.action=="build":
            import shutil
            cpu=json.loads(subprocess.check_output(HOST))
            sizes=args.sizes or SIZES
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                dll=generate(Path(tmp),"build",sizes,WIDTHS,PROFILE)
                args.out.mkdir(parents=True)
                shutil.copyfile(dll,args.out/"panels.dll")
                write(args.out/"manifest.json",dict(cpu=cpu,plans=[
                    [n,w,"alternate","alternate"] for n in sizes for w in WIDTHS]))
            return
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            dll=generate(Path(tmp),"test",SIZES,WIDTHS,PROFILE)
            log=Path(tmp)/"log.json"
            # Pass the dimensions as an integer array to the script.
            import os
            env=dict(os.environ,PANEL_DLL=str(dll),PANEL_OUT=str(log),PANEL_ROOT=str(ROOT))
            command="& (Join-Path $env:PANEL_ROOT 'narrow4-host.ps1') -Dll $env:PANEL_DLL -Out $env:PANEL_OUT -Sizes @("+",".join(map(str,SIZES))+")"
            subprocess.run(["pwsh","-NoProfile","-Command",command],env=env,check=True)
            data=json.loads(log.read_text())
            write(args.out,data)
    print(json.dumps(score(data),indent=2))


if __name__=="__main__":
    main()
