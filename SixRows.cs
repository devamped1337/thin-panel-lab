using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

/// <summary>Same six-row schedule at any supported stride. Uses Direct8 for tails in n.</summary>
public static unsafe class SixRows {
  public static void Multiply(int n,double[] matrix,double[] panel,double[] output){
    if(n<8 || n%4!=0 || !Avx.IsSupported || !Fma.IsSupported){
      ThinDirect8.Multiply(n,matrix,panel,output);return;
    }
    ArgumentNullException.ThrowIfNull(matrix);
    ArgumentNullException.ThrowIfNull(panel);
    ArgumentNullException.ThrowIfNull(output);
    if(matrix.LongLength!=(long)n*n || panel.LongLength!=8L*n || output.LongLength!=8L*n ||
       output==matrix || output==panel)throw new ArgumentException("Invalid shape or output alias");
    fixed(double* a=matrix,b=panel,c=output)Kernel(n,a,b,c);
  }

  [MethodImpl(MethodImplOptions.NoInlining | MethodImplOptions.AggressiveOptimization)]
  static void Kernel(int n,double* a,double* b,double* c){
    int twice=2*n;
    for(int block=0;block<n;block+=6){
      // Recompute the final few complete rows if the group overlaps.
      int i=Math.Min(block,n-6);
      double* lo=a+i*n;double* hi=lo+3*n;double* p=b;
      V u0=V.Zero,u1=V.Zero,u2=V.Zero,u3=V.Zero,u4=V.Zero,u5=V.Zero;
      V v0=V.Zero,v1=V.Zero,v2=V.Zero,v3=V.Zero,v4=V.Zero,v5=V.Zero;
      for(int j=0;j<n;j+=4){
          V x,y,k;
          x=Avx.LoadVector256(p+0);y=Avx.LoadVector256(p+4);
          k=Avx.BroadcastScalarToVector256(lo+0);
          u0=Fma.MultiplyAdd(k,x,u0);v0=Fma.MultiplyAdd(k,y,v0);
          k=Avx.BroadcastScalarToVector256(lo+n+0);
          u1=Fma.MultiplyAdd(k,x,u1);v1=Fma.MultiplyAdd(k,y,v1);
          k=Avx.BroadcastScalarToVector256(lo+twice+0);
          u2=Fma.MultiplyAdd(k,x,u2);v2=Fma.MultiplyAdd(k,y,v2);
          k=Avx.BroadcastScalarToVector256(hi+0);
          u3=Fma.MultiplyAdd(k,x,u3);v3=Fma.MultiplyAdd(k,y,v3);
          k=Avx.BroadcastScalarToVector256(hi+n+0);
          u4=Fma.MultiplyAdd(k,x,u4);v4=Fma.MultiplyAdd(k,y,v4);
          k=Avx.BroadcastScalarToVector256(hi+twice+0);
          u5=Fma.MultiplyAdd(k,x,u5);v5=Fma.MultiplyAdd(k,y,v5);
          x=Avx.LoadVector256(p+8);y=Avx.LoadVector256(p+12);
          k=Avx.BroadcastScalarToVector256(lo+1);
          u0=Fma.MultiplyAdd(k,x,u0);v0=Fma.MultiplyAdd(k,y,v0);
          k=Avx.BroadcastScalarToVector256(lo+n+1);
          u1=Fma.MultiplyAdd(k,x,u1);v1=Fma.MultiplyAdd(k,y,v1);
          k=Avx.BroadcastScalarToVector256(lo+twice+1);
          u2=Fma.MultiplyAdd(k,x,u2);v2=Fma.MultiplyAdd(k,y,v2);
          k=Avx.BroadcastScalarToVector256(hi+1);
          u3=Fma.MultiplyAdd(k,x,u3);v3=Fma.MultiplyAdd(k,y,v3);
          k=Avx.BroadcastScalarToVector256(hi+n+1);
          u4=Fma.MultiplyAdd(k,x,u4);v4=Fma.MultiplyAdd(k,y,v4);
          k=Avx.BroadcastScalarToVector256(hi+twice+1);
          u5=Fma.MultiplyAdd(k,x,u5);v5=Fma.MultiplyAdd(k,y,v5);
          x=Avx.LoadVector256(p+16);y=Avx.LoadVector256(p+20);
          k=Avx.BroadcastScalarToVector256(lo+2);
          u0=Fma.MultiplyAdd(k,x,u0);v0=Fma.MultiplyAdd(k,y,v0);
          k=Avx.BroadcastScalarToVector256(lo+n+2);
          u1=Fma.MultiplyAdd(k,x,u1);v1=Fma.MultiplyAdd(k,y,v1);
          k=Avx.BroadcastScalarToVector256(lo+twice+2);
          u2=Fma.MultiplyAdd(k,x,u2);v2=Fma.MultiplyAdd(k,y,v2);
          k=Avx.BroadcastScalarToVector256(hi+2);
          u3=Fma.MultiplyAdd(k,x,u3);v3=Fma.MultiplyAdd(k,y,v3);
          k=Avx.BroadcastScalarToVector256(hi+n+2);
          u4=Fma.MultiplyAdd(k,x,u4);v4=Fma.MultiplyAdd(k,y,v4);
          k=Avx.BroadcastScalarToVector256(hi+twice+2);
          u5=Fma.MultiplyAdd(k,x,u5);v5=Fma.MultiplyAdd(k,y,v5);
          x=Avx.LoadVector256(p+24);y=Avx.LoadVector256(p+28);
          k=Avx.BroadcastScalarToVector256(lo+3);
          u0=Fma.MultiplyAdd(k,x,u0);v0=Fma.MultiplyAdd(k,y,v0);
          k=Avx.BroadcastScalarToVector256(lo+n+3);
          u1=Fma.MultiplyAdd(k,x,u1);v1=Fma.MultiplyAdd(k,y,v1);
          k=Avx.BroadcastScalarToVector256(lo+twice+3);
          u2=Fma.MultiplyAdd(k,x,u2);v2=Fma.MultiplyAdd(k,y,v2);
          k=Avx.BroadcastScalarToVector256(hi+3);
          u3=Fma.MultiplyAdd(k,x,u3);v3=Fma.MultiplyAdd(k,y,v3);
          k=Avx.BroadcastScalarToVector256(hi+n+3);
          u4=Fma.MultiplyAdd(k,x,u4);v4=Fma.MultiplyAdd(k,y,v4);
          k=Avx.BroadcastScalarToVector256(hi+twice+3);
          u5=Fma.MultiplyAdd(k,x,u5);v5=Fma.MultiplyAdd(k,y,v5);
          lo+=4;hi+=4;p+=32;
      }
      double* z=c+8*i;
      Avx.Store(z+0,u0);Avx.Store(z+4,v0);
      Avx.Store(z+8,u1);Avx.Store(z+12,v1);
      Avx.Store(z+16,u2);Avx.Store(z+20,v2);
      Avx.Store(z+24,u3);Avx.Store(z+28,v3);
      Avx.Store(z+32,u4);Avx.Store(z+36,v4);
      Avx.Store(z+40,u5);Avx.Store(z+44,v5);
    }
  }
}
