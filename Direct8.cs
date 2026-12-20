using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

/// <summary>Row-major double precision multiplication A[n,n] B[n,8] into C[n,8].</summary>
public static unsafe class ThinDirect8 {
  // No packing or scratch arrays. Inputs may share storage, output must be separate.
  public static void Multiply(int n,double[] matrix,double[] panel,double[] output){
    ArgumentNullException.ThrowIfNull(matrix);
    ArgumentNullException.ThrowIfNull(panel);
    ArgumentNullException.ThrowIfNull(output);
    if(n<=0)throw new ArgumentOutOfRangeException(nameof(n));
    if(matrix.LongLength!=(long)n*n || panel.LongLength!=8L*n || output.LongLength!=8L*n)
      throw new ArgumentException("Expected exactly n*n, n*8 and n*8 doubles.");
    if(ReferenceEquals(matrix,output) || ReferenceEquals(panel,output))
      throw new ArgumentException("The output must not overlap either input.");
    if((n&3)==0 && Avx.IsSupported && Fma.IsSupported){
      fixed(double* a=matrix,b=panel,c=output)Leaf8(a,n,b,c,n);
    }else{
      // Keep fused rounding and the same j order for every output.
      for(int i=0;i<n;i++)for(int k=0;k<8;k++){
        double v=0;
        for(int j=0;j<n;j++)v=Math.FusedMultiplyAdd(matrix[i*n+j],panel[8*j+k],v);
        output[8*i+k]=v;
      }
    }
  }

  // Four outputs of width eight. Two successive j values in each iteration.
  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  internal static void Step8(double* a,int ld,double* b,
                    ref V u0,ref V v0,ref V u1,ref V v1,
                    ref V u2,ref V v2,ref V u3,ref V v3){
    V x=Avx.LoadVector256(b),y=Avx.LoadVector256(b+4);
    V k=Avx.BroadcastScalarToVector256(a);
    u0=Fma.MultiplyAdd(k,x,u0);v0=Fma.MultiplyAdd(k,y,v0);
    k=Avx.BroadcastScalarToVector256(a+ld);
    u1=Fma.MultiplyAdd(k,x,u1);v1=Fma.MultiplyAdd(k,y,v1);
    k=Avx.BroadcastScalarToVector256(a+2*ld);
    u2=Fma.MultiplyAdd(k,x,u2);v2=Fma.MultiplyAdd(k,y,v2);
    k=Avx.BroadcastScalarToVector256(a+3*ld);
    u3=Fma.MultiplyAdd(k,x,u3);v3=Fma.MultiplyAdd(k,y,v3);
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization | MethodImplOptions.NoInlining)]
  internal static void Leaf8(double* a,int ld,double* b,double* c,int n){
    for(int i=0;i<n;i+=4){
      V u0=V.Zero,u1=V.Zero,u2=V.Zero,u3=V.Zero;
      V v0=V.Zero,v1=V.Zero,v2=V.Zero,v3=V.Zero;
      double* row=a+i*ld;
      for(int j=0;j<n;j+=2){
        Step8(row+j,ld,b+8*j,ref u0,ref v0,ref u1,ref v1,ref u2,ref v2,ref u3,ref v3);
        Step8(row+j+1,ld,b+8*j+8,ref u0,ref v0,ref u1,ref v1,ref u2,ref v2,ref u3,ref v3);
      }
      double* z=c+8*i;
      Avx.Store(z,u0);Avx.Store(z+4,v0);Avx.Store(z+8,u1);Avx.Store(z+12,v1);
      Avx.Store(z+16,u2);Avx.Store(z+20,v2);Avx.Store(z+24,u3);Avx.Store(z+28,v3);
    }
  }

}
