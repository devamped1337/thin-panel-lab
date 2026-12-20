"""Generate dimension-specific C# methods for the Direct8 benchmark grid."""
import argparse
import json
from pathlib import Path

SIZES = [64, 128, 256, 504, 512, 1000, 1024, 1536]
PLANS = [(r, u, False) for r in (4, 5, 6) for u in (2, 4, 8)]
PLANS += [(r, 4, True) for r in (4, 5, 6)]


def name(plan):
    r, u, aligned = plan
    return f"R{r}U{u}" + ("A" if aligned else "")


def method(n, plan):
    rows, step, aligned = plan
    assert n >= rows and n % step == 0
    load = "LoadAlignedVector256" if aligned else "LoadVector256"
    yield "  [MethodImpl(MethodImplOptions.AggressiveOptimization | MethodImplOptions.NoInlining)]"
    yield f"  static void N{n}{name(plan)}(double[] a,double[] b,double[] c){{"
    yield f"    if(a.Length!={n*n} || b.Length!={8*n} || c.Length!={8*n} || c==a || c==b)"
    yield '      throw new ArgumentException("Invalid panel shape or output alias");'
    yield "    fixed(double* pa=a,pb=b,pc=c){"
    if aligned:
        yield f"      double* scratch=stackalloc double[{8*n+7}];"
        yield "      double* panel=(double*)(((nuint)scratch+63)&~(nuint)63);"
        yield f"      Buffer.MemoryCopy(pb,panel,{64*n},{64*n});"
    else:
        yield "      double* panel=pb;"
    # The last group can overlap the previous one. It recomputes whole rows
    # with the same summation order, never reading output or going past n.
    yield f"      for(int block=0;block<{n};block+={rows}){{"
    yield f"        int i=Math.Min(block,{n-rows});"
    yield f"        double* x=pa+i*{n};double* y=panel;"
    for r in range(rows):
        yield f"        V u{r}=V.Zero,v{r}=V.Zero;"
    yield f"        for(int j=0;j<{n};j+={step}){{"
    yield "          V l,h,k;"
    for t in range(step):
        yield f"          l=Avx.{load}(y+{8*t});h=Avx.{load}(y+{8*t+4});"
        for r in range(rows):
            yield f"          k=Avx.BroadcastScalarToVector256(x+{r*n+t});"
            yield f"          u{r}=Fma.MultiplyAdd(k,l,u{r});v{r}=Fma.MultiplyAdd(k,h,v{r});"
    yield f"          x+={step};y+={8*step};"
    yield "        }"
    yield "        double* z=pc+i*8;"
    for r in range(rows):
        yield f"        Avx.Store(z+{8*r},u{r});Avx.Store(z+{8*r+4},v{r});"
    yield "      }"
    yield "    }"
    yield "  }"


def generate(training, control):
    print("""using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;
public static unsafe class Tuned8 {""")
    if training:
        print("  public static readonly string[] Names={" +
              ",".join(json.dumps(name(p)) for p in PLANS) + "};")
        print("  public static Action<double[],double[],double[]>[] Candidates(int n){")
        print("    if(!Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();")
        print("    switch(n){")
        for n in SIZES:
            print(f"      case {n}:return new Action<double[],double[],double[]>[]{{" +
                  ",".join(f"N{n}{name(p)}" for p in PLANS) + "};")
        print("      default:throw new ArgumentOutOfRangeException();\n    }\n  }")
    else:
        table = json.loads(Path(__file__).with_name("plans8.json").read_text(encoding="utf-8"))
        if set(table) != set(map(str, SIZES)):
            raise ValueError("Unexpected shape table")
        selected = {n: next(p for p in PLANS if name(p) == table[str(n)]) for n in SIZES}
        print("  public static void Multiply(int n,double[] a,double[] b,double[] c){")
        print("    ArgumentNullException.ThrowIfNull(a);ArgumentNullException.ThrowIfNull(b);ArgumentNullException.ThrowIfNull(c);")
        print("    if(Avx2.IsSupported && Fma.IsSupported)switch(n){")
        for n in SIZES:
            print(f"      case {n}:N{n}{name(selected[n])}(a,b,c);return;")
        print("    }\n    ThinDirect8.Multiply(n,a,b,c);\n  }")
        if control:
            print("  internal static void Uniform(int n,double[] a,double[] b,double[] c){")
            print("    if(Avx2.IsSupported && Fma.IsSupported)switch(n){")
            for n in SIZES:
                print(f"      case {n}:N{n}R6U4(a,b,c);return;")
            print("    }\n    ThinDirect8.Multiply(n,a,b,c);\n  }")
    for n in SIZES:
        choices = PLANS if training else [selected[n]]
        if control and not training and (6, 4, False) not in choices:
            choices.append((6, 4, False))
        for p in choices:
            print(*method(n, p), sep="\n")
    print("}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--training", action="store_true")
    parser.add_argument("--control", action="store_true")
    args = parser.parse_args()
    generate(args.training, args.control)
