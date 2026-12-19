using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

public sealed unsafe partial class MklMatch {
  static long Timed3(Action op,int reps){
    long t=Stopwatch.GetTimestamp();
    for(int i=0;i<reps;i++)op();
    return Stopwatch.GetTimestamp()-t;
  }

  public static object Stage3(MklMatch bench,IntPtr module,int w,int n,bool skew){
    if(n<12 || n>8192 || w is not (4 or 8 or 12 or 16 or 32))throw new ArgumentException();
    bool train=bench==null;
    int seed=703901+w*20000+n;
    var rng=new Random(seed);
    var phase=skew?new[]{8,24,56}:new[]{0,0,0};
    var a=new Buffer8(n*n,1,phase[0]);
    var b=new Buffer8(w*n,1,phase[1]);
    var c=new Buffer8(w*n,1,phase[2]);
    for(int i=0;i<n*n;i++)a.data[i]=2*rng.NextDouble()-1;
    for(int i=0;i<n*w;i++)b.data[i]=2*rng.NextDouble()-1;
    var savedA=a.Hash();var savedB=b.Hash();
    void VerifyBuffers(){
      c.Guards();
      if(!savedA.AsSpan().SequenceEqual(a.Hash())||!savedB.AsSpan().SequenceEqual(b.Hash()))
        throw new Exception("Input or guard changed");
    }
    var truth=new double[w*n];
    for(int i=0;i<n;i++)for(int j=0;j<n;j++){
      double v=a.data[i*n+j];
      for(int lane=0;lane<w;lane++)
        truth[w*i+lane]=Math.FusedMultiplyAdd(v,b.data[w*j+lane],truth[w*i+lane]);
    }
    Action Bind(IntPtr fn)=>()=>((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)fn)(a.data,b.data,c.data);
    var ops=new Action[train?6:3];
    int status=-1;
    IntPtr handle=IntPtr.Zero;
    bool changed=false;
    try{
      if(train){
        for(int i=0;i<6;i++)ops[i]=Bind(NativeLibrary.GetExport(module,$"candidate_{w}_{n}_{i}"));
      }else{
        ops[1]=Bind(NativeLibrary.GetExport(module,$"cpu_{w}_{n}"));
        changed=NativeLibrary.TryGetExport(module,$"prior_{w}_{n}",out var old);
        ops[0]=changed?Bind(old):ops[1];
        bench.Check();
        status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)bench.create)
          (&handle,101,111,111,n,w,n,1,n,w,0,w);
        if(status==0 && handle!=IntPtr.Zero){
          IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)bench.get)(handle);
          if(fn==IntPtr.Zero)throw new Exception("Missing Intel kernel");
          IntPtr plan=handle;
          ops[2]=()=>((delegate* unmanaged[Cdecl]<IntPtr,double*,double*,double*,void>)fn)
              (plan,a.data,b.data,c.data);
        }else if(status==1){
          ops[2]=()=>((delegate* unmanaged[Cdecl]<int,int,int,int,int,int,double,double*,int,double*,int,double,double*,int,void>)bench.gemm)
              (101,111,111,n,w,n,1,a.data,n,b.data,w,0,c.data,w);
        }else throw new Exception("Intel JIT error "+status);
      }
      double err=0;
      for(int m=0;m<ops.Length;m++){
        new Span<double>(c.data,w*n).Fill(double.NaN);
        ops[m]();
        double e=0,d=0;
        for(int i=0;i<w*n;i++){
          double v=truth[i],x=c.data[i];
          if(!double.IsFinite(x)||((train||m!=2)&&BitConverter.DoubleToInt64Bits(x)!=BitConverter.DoubleToInt64Bits(v)))
            throw new Exception($"Mismatch n={n} w={w} choice={m} index={i}");
          e+=(x-v)*(x-v);d+=v*v;
        }
        err=Math.Max(err,Math.Sqrt(e/d));
        if(!(err<1e-11))throw new Exception("Excess error");
        VerifyBuffers();
      }
      // Mirrored test order. Each of six permutations occurs twice.
      int[][] perm={new[]{0,1,2},new[]{0,2,1},new[]{1,0,2},new[]{1,2,0},new[]{2,0,1},new[]{2,1,0}};
      int[] order={0,1,2,3,4,5,6,7,8,9,10,11};
      var shuffle=new Random(2*seed+(skew?1:0));
      for(int i=11;i>0;i--){
        int j=shuffle.Next(i+1);
        (order[i],order[j])=(order[j],order[i]);
      }
      var ticks=new long[72];
      foreach(var op in ops)Timed3(op,2);
      int reps=1;
      while(reps<8192 && Timed3(ops[0],reps)<Stopwatch.Frequency*0.0009)reps*=2;
      for(int i=0;i<12;i++)for(int j=0;j<6;j++){
        int code=order[i];
        int m=train?(code+(code<6?j:5-j))%6:perm[code%6][j<3?j:5-j];
        ticks[6*i+j]=Timed3(ops[m],reps);
      }
      bench?.Check();VerifyBuffers();
      return new {n,w,seed,phase,status,changed,err,reps,order,ticks};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)bench.destroy)(handle)!=0)
        throw new Exception("Intel JIT cleanup failed");
      GC.KeepAlive(a);GC.KeepAlive(b);GC.KeepAlive(c);
    }
  }
}
