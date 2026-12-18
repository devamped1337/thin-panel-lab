using System;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

// Rows of the right-hand side store x0..x3 then y0..y3.
// Four independent two-column transformations run in parallel.
public static unsafe class PanelAVX {
  static double[] A,B,C,R,L,D;
  static int N;
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Pack(){
    Array.Clear(R); Array.Clear(L);
    for(int i=0,t=0;i<N;i++)for(int j=0;j<N;j++){
      double a=A[i*N+j];
      R[i]+=a;L[j]+=a;
      if(i<j)D[t++]=a-A[j*N+i];
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Direct(){
    int n=N;
    fixed(double* a=A,b=B,c=C){
      for(int i=0;i<n;i++){
        V u=V.Zero,w=V.Zero,g=V.Zero,h=V.Zero;
        for(int j=0;j<n;j+=2){
          V v=Avx.BroadcastScalarToVector256(a+i*n+j);
          V t=Avx.BroadcastScalarToVector256(a+i*n+j+1);
          u=Fma.MultiplyAdd(v,Avx.LoadVector256(b+8*j),u);
          w=Fma.MultiplyAdd(v,Avx.LoadVector256(b+8*j+4),w);
          g=Fma.MultiplyAdd(t,Avx.LoadVector256(b+8*j+8),g);
          h=Fma.MultiplyAdd(t,Avx.LoadVector256(b+8*j+12),h);
        }
        Avx.Store(c+i*8,u+g);Avx.Store(c+i*8+4,w+h);
      }
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Pair(){
    Array.Clear(C);
    int n=N;
    fixed(double* a=A,b=B,c=C,d=D){
      for(int i=0,t=0;i<n;i++){
        V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4),s=x+y;
        V diag=Avx.BroadcastScalarToVector256(a+i*n+i)*s;
        V u=Avx.LoadVector256(c+8*i)+diag,w=Avx.LoadVector256(c+8*i+4)+diag;
        for(int j=i+1;j<n;j++,t++){
          V v=Avx.LoadVector256(b+8*j+4);
          V p=Avx.BroadcastScalarToVector256(a+i*n+j)*(Avx.LoadVector256(b+8*j)+y);
          V q=Avx.BroadcastScalarToVector256(a+j*n+i)*(x+v);
          V r=Avx.BroadcastScalarToVector256(d+t)*(v-y);
          u+=p; w+=q+r;
          Avx.Store(c+8*j,Avx.LoadVector256(c+8*j)+q);
          Avx.Store(c+8*j+4,Avx.LoadVector256(c+8*j+4)+(p+r));
        }
        V corr=Vector256.Create(R[i])*y;
        Avx.Store(c+8*i,u-corr);
        Avx.Store(c+8*i+4,Fma.MultiplyAddNegated(Vector256.Create(L[i]),s,w+corr));
      }
    }
  }
  static void Check(){
    Direct();double[] reference=(double[])C.Clone();Pack();Pair();
    for(int i=0;i<C.Length;i++)if(C[i]!=reference[i])throw new Exception("integer test failed");
  }
  static double Time(Action f,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int i=0;i<reps;i++)f();
    return 1000.0*(Stopwatch.GetTimestamp()-start)/Stopwatch.Frequency;
  }
  public static object Measure(int n,int seed){
    if(!Avx2.IsSupported||!Fma.IsSupported||Vector256<double>.Count!=4)throw new PlatformNotSupportedException();
    if(n<2||n>2048||n%2!=0)throw new ArgumentException("Use even n in [2,2048]");
    var rng=new Random(seed);N=n;
    A=new double[n*n];B=new double[n*8];C=new double[n*8];
    R=new double[n];L=new double[n];D=new double[n*(n-1)/2];
    for(int i=0;i<A.Length;i++)A[i]=rng.Next(-128,128);
    for(int i=0;i<B.Length;i++)B[i]=rng.Next(-128,128);
    Check();
    for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
    for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
    Direct();double[] reference=(double[])C.Clone();Pack();Pair();
    double err=0,den=0;
    for(int i=0;i<C.Length;i++){double e=C[i]-reference[i];err+=e*e;den+=reference[i]*reference[i];}
    double rel=Math.Sqrt(err/den);if(!(rel<1e-11))throw new Exception("roundoff test failed");
    Action[] f={Direct,Pack,Pair,()=>{Pack();Pair();}};
    var reps=new int[4];var ms=new double[4][];var med=new double[4];
    for(int k=0;k<4;k++){
      ms[k]=new double[12];int r=1;
      while(Time(f[k],r)<4&&r<16384)r*=2;
      reps[k]=r;
    }
    for(int r=0;r<12;r++)for(int j=0;j<4;j++){
      int k=(r+((r/4)%2==0?j:3-j))%4;
      ms[k][r]=Time(f[k],reps[k])/reps[k];
    }
    for(int i=0;i<4;i++){var x=(double[])ms[i].Clone();Array.Sort(x);med[i]=(x[5]+x[6])/2;}
    return new {n,seed,rel,reps,med,ms};
  }
}
