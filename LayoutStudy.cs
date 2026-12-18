using System;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

// Rows of the right-hand side store x0..x3 then y0..y3.
// Four independent two-column transformations run in parallel.
public sealed unsafe partial class LayoutStudy {
  double[] A,B,C,R,L,D;
  int N;
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Pack(){
    Array.Clear(R); Array.Clear(L);
    for(int i=0,t=0;i<N;i++)for(int j=0;j<N;j++){
      double a=A[i*N+j];
      R[i]+=a;L[j]+=a;
      if(i<j)D[t++]=a-A[j*N+i];
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Direct(){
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
  void Pair(){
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
  // The preceding three methods mirror the original PanelAVX kernels.
  // AB streams two opposite entries together. ABD includes their difference.
  double[] AB,ABD;
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void PackRows(double[] dst, bool keepDiff){
    Array.Clear(R);Array.Clear(L);
    for(int i=0,t=0;i<N;i++)for(int j=0;j<N;j++){
      double a=A[i*N+j];
      R[i]+=a;L[j]+=a;
      if(i<j){
        double b=A[j*N+i];
        dst[t++]=a;dst[t++]=b;
        if(keepDiff)dst[t++]=a-b;
      }
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Packed2(){
    Array.Clear(C);
    int n=N;
    fixed(double* a=A,b=B,c=C,d=AB){
      for(int i=0,t=0;i<n;i++){
        V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4),s=x+y;
        V diag=Avx.BroadcastScalarToVector256(a+i*n+i)*s;
        V u=Avx.LoadVector256(c+8*i)+diag,w=Avx.LoadVector256(c+8*i+4)+diag;
        for(int j=i+1;j<n;j++,t+=2){
          V v=Avx.LoadVector256(b+8*j+4);
          V left=Avx.BroadcastScalarToVector256(d+t);
          V right=Avx.BroadcastScalarToVector256(d+t+1);
          V diff=left-right;
          V p=left*(Avx.LoadVector256(b+8*j)+y);
          V q=right*(x+v);
          V r=diff*(v-y);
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
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Packed3(){
    Array.Clear(C);
    int n=N;
    fixed(double* a=A,b=B,c=C,d=ABD){
      for(int i=0,t=0;i<n;i++){
        V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4),s=x+y;
        V diag=Avx.BroadcastScalarToVector256(a+i*n+i)*s;
        V u=Avx.LoadVector256(c+8*i)+diag,w=Avx.LoadVector256(c+8*i+4)+diag;
        for(int j=i+1;j<n;j++,t+=3){
          V v=Avx.LoadVector256(b+8*j+4);
          V left=Avx.BroadcastScalarToVector256(d+t);
          V right=Avx.BroadcastScalarToVector256(d+t+1);
          V diff=Avx.BroadcastScalarToVector256(d+t+2);
          V p=left*(Avx.LoadVector256(b+8*j)+y);
          V q=right*(x+v);
          V r=diff*(v-y);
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
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Strided(double[] padded,int pitch){
    Array.Clear(C);
    int n=N;
    fixed(double* a=padded,b=B,c=C,d=D){
      for(int i=0,t=0;i<n;i++){
        V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4),s=x+y;
        V diag=Avx.BroadcastScalarToVector256(a+i*pitch+i)*s;
        V u=Avx.LoadVector256(c+8*i)+diag,w=Avx.LoadVector256(c+8*i+4)+diag;
        for(int j=i+1;j<n;j++,t++){
          V v=Avx.LoadVector256(b+8*j+4);
          V p=Avx.BroadcastScalarToVector256(a+i*pitch+j)*(Avx.LoadVector256(b+8*j)+y);
          V q=Avx.BroadcastScalarToVector256(a+j*pitch+i)*(x+v);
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
  // Change the leading dimension while holding the logical matrix fixed.
  public static object Stride(int n,int seed){
    if(!Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    if(n<4||n>2048||n%4!=0)throw new ArgumentException("Unexpected side");
    return new LayoutStudy().RunStride(n,seed);
  }
  object RunStride(int n,int seed){
    N=n;var rng=new Random(seed);
    A=new double[n*n];B=new double[n*8];C=new double[n*8];
    R=new double[n];L=new double[n];D=new double[n*(n-1)/2];
    for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
    for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
    Pack();Pair();double[] reference=(double[])C.Clone();
    int[] pads={0,1,8,24};
    var fs=new Action[4];var ms=new double[4][];var med=new double[4];
    var reps=new int[4];
    for(int k=0;k<4;k++){
      int pitch=n+pads[k];
      double[] buf=new double[pitch*n];
      Array.Fill(buf,double.NaN);
      for(int i=0;i<n;i++)Array.Copy(A,i*n,buf,i*pitch,n);
      fs[k]=()=>Strided(buf,pitch);
      ms[k]=new double[12];
      fs[k]();
      for(int i=0;i<C.Length;i++)
        if(BitConverter.DoubleToInt64Bits(C[i])!=BitConverter.DoubleToInt64Bits(reference[i]))
          throw new Exception("stride changed output");
      int count=1;
      while(Time(fs[k],count)*count<3 && count<16384)count*=2;
      reps[k]=count;
    }
    for(int r=0;r<12;r++)for(int j=0;j<4;j++){
      int k=(r+(r<6?j:3-j))%4;
      ms[k][r]=Time(fs[k],reps[k]);
    }
    for(int i=0;i<4;i++){
      var x=(double[])ms[i].Clone();Array.Sort(x);med[i]=(x[5]+x[6])/2;
    }
    return new {n,seed,pads,reps,med,ms};
  }
  // Four rows share every load from B. Each output lane sums j in order.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Direct4(){
    int n=N;
    fixed(double* a=A,b=B,c=C){
      for(int i=0;i<n;i+=4){
        V a0=V.Zero,a1=V.Zero,a2=V.Zero,a3=V.Zero;
        V b0=V.Zero,b1=V.Zero,b2=V.Zero,b3=V.Zero;
        double* row=a+i*n;
        for(int j=0;j<n;j++){
          V x=Avx.LoadVector256(b+j*8),y=Avx.LoadVector256(b+j*8+4);
          V m=Avx.BroadcastScalarToVector256(row+j);
          a0=Fma.MultiplyAdd(m,x,a0);b0=Fma.MultiplyAdd(m,y,b0);
          m=Avx.BroadcastScalarToVector256(row+n+j);
          a1=Fma.MultiplyAdd(m,x,a1);b1=Fma.MultiplyAdd(m,y,b1);
          m=Avx.BroadcastScalarToVector256(row+2*n+j);
          a2=Fma.MultiplyAdd(m,x,a2);b2=Fma.MultiplyAdd(m,y,b2);
          m=Avx.BroadcastScalarToVector256(row+3*n+j);
          a3=Fma.MultiplyAdd(m,x,a3);b3=Fma.MultiplyAdd(m,y,b3);
        }
        double* z=c+8*i;
        Avx.Store(z,a0);Avx.Store(z+4,b0);Avx.Store(z+8,a1);Avx.Store(z+12,b1);
        Avx.Store(z+16,a2);Avx.Store(z+20,b2);Avx.Store(z+24,a3);Avx.Store(z+28,b3);
      }
    }
  }
  double[] Reference(){
    var z=new double[N*8];
    for(int i=0;i<N;i++)for(int j=0;j<N;j++)for(int k=0;k<8;k++)
      z[8*i+k]+=A[i*N+j]*B[8*j+k];
    return z;
  }
  double[] Validate(bool integral){
    Pack();PackRows(AB,false);PackRows(ABD,true);
    var expected=Reference();double[] unpaired=null;
    var fs=new Action[]{Direct,Direct4,Pair,Packed2,Packed3};
    var errors=new double[fs.Length];
    for(int t=0;t<fs.Length;t++){
      Array.Fill(C,double.NaN);fs[t]();
      if(t==2)unpaired=(double[])C.Clone();
      double sum=0,norm=0;
      for(int i=0;i<C.Length;i++){
        if(integral && C[i]!=expected[i])throw new Exception("integer mismatch");
        if(t>2 && BitConverter.DoubleToInt64Bits(C[i])!=BitConverter.DoubleToInt64Bits(unpaired[i]))
          throw new Exception("layout changed output");
        double e=C[i]-expected[i];sum+=e*e;norm+=expected[i]*expected[i];
      }
      errors[t]=Math.Sqrt(sum/norm);
      if(!(errors[t]<1e-11))throw new Exception("floating-point mismatch");
    }
    return errors;
  }
  static double Time(Action f,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int i=0;i<reps;i++)f();
    return 1000.0*(Stopwatch.GetTimestamp()-start)/Stopwatch.Frequency/reps;
  }
  public static object Measure(int n,int seed){
    if(!Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    if(n<4||n>2048||n%4!=0)throw new ArgumentException("Side must be divisible by four and in [4,2048]");
    return new LayoutStudy().Run(n,seed);
  }
  object Run(int n,int seed){
    var rng=new Random(seed);N=n;
    A=new double[n*n];B=new double[n*8];C=new double[n*8];
    R=new double[n];L=new double[n];D=new double[n*(n-1)/2];
    AB=new double[2*D.Length];ABD=new double[3*D.Length];
    for(int i=0;i<A.Length;i++)A[i]=rng.Next(-128,128);
    for(int i=0;i<B.Length;i++)B[i]=rng.Next(-128,128);
    Validate(true);
    for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
    for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
    var rel=Validate(false);
    for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
    var rel2=Validate(false);
    Action[] f={Direct,Direct4,Pair,Packed2,Packed3,Pack,()=>PackRows(AB,false),()=>PackRows(ABD,true)};
    var reps=new int[8];var ms=new double[8][];var med=new double[8];
    for(int k=0;k<8;k++){
      ms[k]=new double[16];int count=1;
      while(Time(f[k],count)*count<3 && count<16384)count*=2;
      reps[k]=count;
    }
    // Each method runs in each position twice, once in either direction.
    for(int r=0;r<16;r++)for(int j=0;j<8;j++){
      int k=(r+(r<8?j:7-j))%8;
      ms[k][r]=Time(f[k],reps[k]);
    }
    for(int i=0;i<8;i++){
      var x=(double[])ms[i].Clone();Array.Sort(x);med[i]=(x[7]+x[8])/2;
    }
    return new {n,seed,rel,rel2,reps,med,ms};
  }
}
