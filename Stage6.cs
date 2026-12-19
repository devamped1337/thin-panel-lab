using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V = System.Runtime.Intrinsics.Vector256<double>;

public sealed unsafe partial class MklMatch {
  public object Stage6(IntPtr module,int a,int b,int c,int width,int seed,bool strip,bool final){
    int n=2*a*b*c;
    if((width!=2 && width!=8) || n<4 || n>2048 || a<=0 || b<=0 || c<=0)
      throw new ArgumentException();
    var A=new double[n*n]; var B=new double[n*width];
    var C=new double[B.Length]; var target=new double[B.Length];
    var alg=new Four5(a,b,c);
    var next=new Four6(a,b,c);
    Action tiled=width==2?()=>next.Apply2(B,C):()=>next.Apply8(B,C);
    Action apply=width==2?()=>alg.Apply2(B,C):()=>alg.Apply8(B,C);
    Action direct=()=>Two5(n,A,B,C);
    if(width==8){
      IntPtr ptr=NativeLibrary.GetExport(module,$"cpu_8_{n}");
      direct=()=>{
        fixed(double* p=A,q=B,r=C)
          ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)ptr)(p,q,r);
      };
    }
    Check();
    IntPtr handle=IntPtr.Zero;
    try{
      int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
        (&handle,101,111,111,n,width,n,1,n,width,0,width);
      if(status!=0 || handle==IntPtr.Zero)throw new Exception("oneMKL JIT status "+status);
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("Missing JIT");
      IntPtr plan=handle;
      Action fast=width==8?()=>next.ApplyStrip8(B,C):()=>next.ApplyStrip2(B,C);
      if(final)tiled=fast;
      Action[] ops={direct,()=>Created(fn,plan,A,B,C),apply,tiled,()=>{alg.Make(A);apply();},()=>{next.Make(A);tiled();}};
      if(strip){
        ops[4]=fast;
        ops[5]=()=>{next.Make(A);fast();};
      }
      var compare=new double[B.Length];
      var rng=new Random(seed);
      void Reference(){
        for(int i=0;i<n;i++)for(int j=0;j<width;j++){
          double acc=0;
          for(int k=0;k<n;k++)acc=Math.FusedMultiplyAdd(A[i*n+k],B[k*width+j],acc);
          target[i*width+j]=acc;
        }
      }
      double[] Validate(bool exact,bool stress){
        Reference();
        var errors=new double[ops.Length];
        for(int m=0;m<ops.Length;m++){
          Array.Fill(C,double.NaN);
          ops[m]();
          if(strip && m==3)Array.Copy(C,compare,C.Length);
          if(strip && m>3 && !C.AsSpan().SequenceEqual(compare))
            throw new Exception("Strip disagreement");
          for(int j=0;j<width;j++){
            double diff=0,norm=0;
            for(int k=j;k<C.Length;k+=width){
              double e=C[k]-target[k];
              if(!double.IsFinite(e) || (exact && e!=0))throw new Exception("Output mismatch");
              diff+=e*e; norm+=target[k]*target[k];
            }
            if(!stress || j>=width/2)
              errors[m]=Math.Max(errors[m],Math.Sqrt(diff/Math.Max(norm,1e-100)));
          }
          if(!stress && errors[m]>1e-10)throw new Exception("Excessive relative error");
        }
        return errors;
      }
      for(int i=0;i<A.Length;i++)A[i]=rng.Next(-4,5);
      for(int i=0;i<B.Length;i++)B[i]=rng.Next(-4,5);
      alg.Make(A); next.Make(A);
      Validate(true,false);
      for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
      for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
      alg.Make(A); next.Make(A);
      var normal=Validate(false,false);
      // A new RHS must also work with the previous plan.
      for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
      var reused=Validate(false,false);
      int[] reps=new int[ops.Length];
      for(int m=0;m<ops.Length;m++){
        ops[m]();
        long ticks=Elapsed5(ops[m],2);
        reps[m]=(int)Math.Clamp(Math.Ceiling(.002*Stopwatch.Frequency/Math.Max(ticks,1)),1,2048);
      }
      var rounds=new long[6][];
      for(int t=0;t<6;t++){
        rounds[t]=new long[ops.Length];
        // Each method appears once per slot and follows each other method once.
        foreach(int shift in new[]{0,1,5,2,4,3}){
          int m=(t+shift)%ops.Length;
          rounds[t][m]=Elapsed5(ops[m],reps[m]);
        }
      }
      for(int k=0;k<B.Length;k++)if(k%width<width/2)B[k]*=1099511627776.0;
      var stress=Validate(false,true);
      Check();
      return new {n,width,seed,radices=new[]{a,b,c},normal,reused,stress,reps,rounds};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("JIT release failed");
    }
  }
}
