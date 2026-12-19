"""Independent x86-64 Linux probe. Run under stock CPython 3.12 with GCC."""
import ctypes as ct
import os
from pathlib import Path
import platform
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent


def build():
    if (sys.platform != "linux" or platform.machine() != "x86_64" or
            sys.implementation.name != "cpython" or sys.version_info[:2] != (3,12)):
        raise RuntimeError("Expected stock Linux x86-64 CPython 3.12")
    with TemporaryDirectory() as folder:
        flags = ["gcc","-std=c11","-O2","-g","-ffreestanding","-fPIC","-shared",
                 "-D__declspec(x)=","-fsanitize=address,undefined","-fno-sanitize-recover=all"]
        for name in ["exact10","exact11","exact12","exact13","stage14-dot"]:
            extra = ["-fwrapv"] if name=="exact10" else []
            if name=="stage14-dot":
                extra = ["-l:libblas.so.3"]
            subprocess.run([*flags,ROOT/(name+".c"),*extra,"-o",Path(folder)/(name+".so")],
                           check=True)
        asan = subprocess.check_output(["gcc","-print-file-name=libasan.so"],text=True).strip()
        env = dict(os.environ,LD_PRELOAD=asan,ASAN_OPTIONS="detect_leaks=0",
                   PYTHONMALLOC="malloc",OPENBLAS_NUM_THREADS="1")
        subprocess.run([sys.executable,"-B",__file__,folder],env=env,check=True)


def run(folder):
    # Replace only the Windows build locations and MKL loader in this process.
    for i in range(10,14):
        sys.modules[f"build{i}"] = SimpleNamespace(root=ROOT,out=folder,
                                                    dll=folder/f"exact{i}.so")
    import exact10
    import exact11
    probe = ct.CDLL(str(folder/"stage14-dot.so"))
    probe.take_peak.restype = probe.slot_count.restype = ct.c_int64
    exact11.mkl = lambda: (probe.checked,)
    import exact12
    import exact13
    if not exact13.adapter():
        raise RuntimeError("CPython layout guard refused the probe")
    rng = Random(140014)
    total = 0

    def compare(plan,a,x,y):
        nonlocal total
        try:
            expected = tuple([sum(u*v for u,v in zip(row,z)) for row in a] for z in (x,y))
            if plan(x,y)!=expected:
                raise ArithmeticError(("final output",len(a)))
            total += 2*len(a)
        finally:
            if hasattr(plan,"close"):
                plan.close()

    for d in (0,1,2):
        for n,w in [((1,383),(2,367),(1,367))[d], (17,513),(33,9),(9,1)]:
            bits = max(1,8*w-8)
            if d:
                _,t,r = exact12.layout(n,bits,d)
            else:
                _,t,r = exact11.layout(n,bits,False)
            bound = n*t*2**(2*(r+d-1))
            if bound>2**53 or (n<=2 and bound!=2**53):
                raise ArithmeticError((d,n,w,bound))
            # Align the largest difference leaf except at the signed guard.
            half = 1<<(r-1)
            val = sum((-half if j//t in (0,3) else half-1) << (r*j)
                      for j in range((8*w-1)//r))
            end = 1<<(8*w-1)
            def draw():
                return rng.choice([-end,end-1,-1,0,1,rng.randrange(-end,end)])
            a = [[val]*n] + [[draw() for _ in range(n)] for _ in range(n-1)]
            x,y = [val]*n,[draw() for _ in range(n)]
            if d<2:
                compare(exact11.prepare(a,bits,"split" if d else "slices"),a,x,y)
            if d:
                for module in (exact12,exact13):
                    compare(module.prepare(a,bits,d,1),a,x,y)
            peak = probe.take_peak()
            print("depth, side, bytes, peak",d,n,w,peak)
            if n<=2 and peak*100 < 98*2**53:
                raise ArithmeticError("Did not exercise near-limit coefficients")

    for n,bits,fixed in [(11,4127,True),(512,104,False),(513,103,False)]:
        end = 1<<bits
        row = [end-1]*n
        col = [-end if i%2 else end-1 for i in range(n)]
        a = [row,col]+[[row[i] if (i+j)%3 else -end for j in range(n)] for i in range(n-2)]
        for grouped in (False,True):
            compare(exact10.prepare(a,bits,grouped,fixed48=fixed),a,row,col)
    print(probe.slot_count(),"checked GEMM outputs,",total,"final integer outputs")


if __name__=="__main__":
    if len(sys.argv)==1:
        build()
    else:
        run(Path(sys.argv[1]))
