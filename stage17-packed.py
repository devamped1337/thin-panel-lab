"""Reproduce the mixed-width comparison with inputs already packed."""
import ctypes as c
from importlib import import_module
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as timer

base = import_module("stage15-bench")
ORDERS = ["".join(p) for p in permutations("LSF")]
GRID = [(200,1024),(256,4096)]


def trial(n,bits,seed):
    import flint17
    import select17 as s
    a,pairs,expected = base.inputs(n,bits,16,16,seed)
    lib = s._native()
    native = flint17.Native(a,bits)
    try:
        w,stride = native.width,native.stride
        matrix = s.Snapshot(a,n,n,w,native.lib).pack(native.lib)
        split = s.split(matrix[0],n,n)
        ops = s.old._limbs()
        scratch = (s.Q*(5*stride*4))()
        out = c.create_string_buffer(16*n*stride)
        rows = []
        for rep,order in enumerate(["LSF",*ORDERS]):
            i = rep%3
            panel = s.Snapshot(pairs[i],n,2,w,native.lib).pack(native.lib)
            cols = s.split(panel[0],2,n)
            native.bridge.load17(native.ops,native.panel,panel[0],1)
            calls = {
                "L":(0,ops,matrix[0],panel[0],None),
                "S":(4,ops,split[0],cols[0],None),
                "F":(3,native.ops,None,native.panel,native.pointers),
            }
            row = {}
            for m in order:
                kind,op,x,y,ptrs = calls[m]
                start = timer()
                ok = lib.launch17(lib.poolops,4,kind,n,stride,0,0,0,op,x,y,out,scratch,ptrs)
                row[m] = timer()-start
                if not ok or s.exact13._result(out,8*stride,n)!=expected[i]:
                    raise ArithmeticError((seed,rep,m))
            if rep:
                rows.append(row)
        return dict(shape=(n,bits),seed=seed,rounds=rows)
    finally:
        native.close()


def report(cases):
    for shape in GRID:
        groups = [case["rounds"] for case in cases if tuple(case["shape"])==shape]
        if len(groups)!=3 or any(["".join(r) for r in g]!=ORDERS for g in groups):
            raise ValueError("Incomplete trial")
        rows = [r for g in groups for r in g]
        def ratio(m):
            v = [r[m]/r["S"] for r in rows]
            return f"{median(v):.3f} ({sum(x>1 for x in v)}/{len(v)})"
        print(*shape,*(round(median(r[k] for r in rows)/1e6,3) for k in "LSF"),
              ratio("L"),ratio("F"))


if __name__=="__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "stage17-local-packed.json")
    if "--report" in sys.argv:
        report(json.loads(path.read_text()))
    else:
        if path.exists():
            raise FileExistsError(path)
        cases = [trial(*shape,177700+i) for i,shape in enumerate(GRID+GRID[::-1]+GRID)]
        path.write_text(json.dumps(cases,indent=1)+"\n")
        report(cases)
