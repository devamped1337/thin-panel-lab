"""Independent warm two-column challenge, with explicit FLINT row parallelism."""
import json
import multiprocessing as mp
from operator import mul
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns as clock, process_time_ns as cpu

ROOT = Path(__file__).resolve().parent
CASES = [(200,1024,"full"),(256,4096,"full"),(200,1024,"mixed"),(256,4096,"mixed")]
# Williams design, one instance of each directed transition within four runs.
ORDERS = ["DFPG","FGDP","GPFD","PDGF"]


def flint():
    sys.path.insert(0,str(ROOT/"blas-deps"/"stage13"/"vendor"))
    import flint as ft
    sys.path.pop(0)
    return ft


def child(pipe):
    ft = flint()
    ft.ctx.threads = 1
    pipe.send(ft.__FLINT_VERSION__)
    while True:
        msg = pipe.recv()
        if msg is None:
            return
        if msg[0]=="matrix":
            a = ft.fmpz_mat(msg[1])
            pipe.send(True)
        else:
            x = ft.fmpz_mat(msg[1])
            t = clock()
            z = a*x
            dt = clock()-t
            pipe.send((dt,[[int(u),int(v)] for u,v in z.tolist()]))


def receive(pipe):
    if not pipe.poll(150):
        raise TimeoutError("FLINT worker did not answer")
    return pipe.recv()


def run(n,bits,kind,seed,pipes,ft):
    import exact13 as fast
    rng = Random(seed)
    def vector():
        def number(b):
            return rng.choice((-1,1))*((1<<(b-1))|rng.getrandbits(b-1))
        v = [number(bits if kind=="full" or i%16==0 else 32) for i in range(n)]
        rng.shuffle(v)
        return v
    a = [vector() for _ in range(n)]
    for i,p in enumerate(pipes):
        p.send(("matrix",a[i*n//4:(i+1)*n//4]))
    for p in pipes:
        receive(p)
    ft.ctx.threads = 4
    mat = ft.fmpz_mat(a)
    plans = {"D":fast.prepare(a,bits,1,4),"G":fast.prev.GMP(a,bits,4)}
    records = []
    try:
        for rep,order in enumerate(["FGPD",*ORDERS]):
            x,y = vector(),vector()
            expected = tuple([sum(map(mul,row,v)) for row in a] for v in (x,y))
            # Equal starting point: Python columns. Include all output conversion and IPC.
            row = {}
            for name in order:
                u,t = cpu(),clock()
                if name in plans:
                    ans = plans[name](x,y)
                elif name=="F":
                    panel = ft.fmpz_mat([[l,r] for l,r in zip(x,y)])
                    product = mat*panel
                    ans = tuple(list(map(int,v)) for v in zip(*product.tolist()))
                    del product,panel
                else:
                    payload = ("panel",[[l,r] for l,r in zip(x,y)])
                    for p in pipes:
                        p.send(payload)
                    pieces = [receive(p) for p in pipes]
                    ans = tuple(map(list,zip(*(item for _,part in pieces for item in part))))
                    row["Pmax"] = max(z[0] for z in pieces)
                    del pieces,payload
                elapsed = clock()-t
                row[name] = elapsed
                if name!="P":
                    row[name+"cpu"] = cpu()-u
                if ans!=expected:
                    raise ArithmeticError((seed,rep,name))
                del ans
            if rep:
                records.append(row)
    finally:
        for plan in plans.values():
            plan.close()
        ft.ctx.threads = 1
    return dict(n=n,bits=bits,kind=kind,seed=seed,rounds=records)


def report(case):
    rows = case["rounds"]
    if ["".join(k for k in r if len(k)==1) for r in rows]!=ORDERS:
        raise ValueError("Missing rounds")
    def rel(m):
        return f"{median(r[m]/r['D'] for r in rows):.3f}({sum(r[m]>r['D'] for r in rows)})"
    print(case["n"],case["bits"],case["kind"],
          *(round(median(r[m] for r in rows)/1e6,2) for m in "DFPG"),
          *(rel(m) for m in ("F","P","G","Pmax")),
          *(round(median(r[m+"cpu"]/r[m] for r in rows),2) for m in "DFG"),flush=True)


def main(path,reverse):
    if path.exists():
        raise FileExistsError(path)
    ft = flint()
    import exact13 as fast
    if not fast.adapter():
        raise RuntimeError("Expected Stage 13 adapter")
    data = dict(python=platform.python_version(),cpu=platform.processor(),
                flint=ft.__FLINT_VERSION__,gmp=fast.prev.gmp()[2],units="ns",cases=[])
    ctx = mp.get_context("spawn")
    pipes,procs = [],[]
    try:
        for _ in range(4):
            p,q = ctx.Pipe()
            proc = ctx.Process(target=child,args=(q,),daemon=True)
            proc.start()
            q.close()
            pipes.append(p)
            procs.append(proc)
        for p in pipes:
            if receive(p)!=data["flint"]:
                raise RuntimeError("FLINT mismatch")
        for i,case in enumerate(reversed(CASES) if reverse else CASES):
            result = run(*case,(148813 if reverse else 147551)+i,pipes,ft)
            data["cases"].append(result)
            path.write_text(json.dumps(data,indent=1)+"\n")
            report(result)
    finally:
        for p in pipes:
            try:
                p.send(None)
            except OSError:
                pass
            p.close()
        for proc in procs:
            proc.join(5)
            if proc.is_alive():
                proc.terminate()
                proc.join()


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage14-local.json")
    reverse = "--reverse" in sys.argv
    if "--report" in sys.argv:
        cases = json.loads(path.read_text())["cases"]
        if [(c["n"],c["bits"],c["kind"]) for c in cases]!=(CASES[::-1] if reverse else CASES):
            raise ValueError("Case grid changed")
        for case in cases:
            report(case)
    else:
        main(path,reverse)
