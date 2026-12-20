using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

public sealed unsafe partial class MklMatch {
  sealed class Buffer4 {
    readonly float[] storage;
    readonly int start, length, count;
    public readonly int stride;
    public readonly float* data;
    const float Guard = -1.033e30f;
    public Buffer4(int length,int count,int phase) {
      this.length=length;this.count=count;
      stride=((length+15)&~15)+32;
      storage=GC.AllocateArray<float>(checked(count*stride+32),pinned:true);
      Array.Fill(storage,Guard);
      fixed(float* p=storage){
        start=16+((phase-(int)((nuint)p&63)+64)&63)/4;
        data=p+start;
      }
      if(((nuint)data&63)!=(nuint)phase)throw new Exception("Wrong alignment");
    }
    public byte[] Hash()=>SHA256.HashData(MemoryMarshal.AsBytes(storage.AsSpan()));
    public void Guards(){
      int pos=0;
      for(int k=0;k<=count;k++){
        int end=k==count?storage.Length:start+k*stride;
        for(;pos<end;pos++)if(storage[pos]!=Guard)throw new Exception("Output overrun");
        pos=end+length;
      }
    }
  }

  static long Time4(Action op,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int i=0;i<reps;i++)op();
    return Stopwatch.GetTimestamp()-start;
  }

  public static object Stage4(MklMatch bench,IntPtr module,int w,int n,bool skew,bool repeat){
    if(n<12||n>8192||w is not (4 or 8 or 12 or 16 or 32))throw new ArgumentException();
    bool train=bench==null;
    int seed=910403+20000*w+n+(repeat?3100000:0);
    var rng=new Random(seed);
    int[] phase=repeat?(skew?new[]{0,44,0}:new[]{28,32,52}):(skew?new[]{4,12,28}:new[]{0,0,0});
    var a=new Buffer4(n*n,1,phase[0]);
    var b=new Buffer4(w*n,1,phase[1]);
    var c=new Buffer4(w*n,1,phase[2]);
    for(int i=0;i<n*n;i++)a.data[i]=(float)(2*rng.NextDouble()-1);
    for(int i=0;i<n*w;i++)b.data[i]=(float)(2*rng.NextDouble()-1);
    var ah=a.Hash();var bh=b.Hash();
    var truth=new float[n*w];
    var exact=new double[n*w];
    for(int i=0;i<n;i++)for(int j=0;j<n;j++){
      float v=a.data[i*n+j];
      for(int k=0;k<w;k++){
        float u=b.data[j*w+k];
        truth[i*w+k]=MathF.FusedMultiplyAdd(v,u,truth[i*w+k]);
        exact[i*w+k]=Math.FusedMultiplyAdd((double)v,u,exact[i*w+k]);
      }
    }
    int[] dp=repeat?(skew?new[]{0,40,0}:new[]{24,32,48}):(skew?new[]{8,24,56}:new[]{0,0,0});
    Buffer8 x=null,y=null,z=null;
    byte[] xh=null,yh=null;
    int status=-1;
    bool changed=false;
    IntPtr handle=IntPtr.Zero;
    Action Bind(IntPtr ptr)=>()=>((delegate* unmanaged[Cdecl]<float*,float*,float*,void>)ptr)(a.data,b.data,c.data);
    var ops=new Action[train?8:5];
    var errors=new double[ops.Length];
    try{
      if(train){
        for(int m=0;m<8;m++)ops[m]=Bind(NativeLibrary.GetExport(module,$"train_{w}_{n}_{m}"));
      }else{
        bench.Check();
        IntPtr direct=NativeLibrary.GetExport(module,$"direct_{w}_{n}");
        ops[0]=Bind(direct);
        changed=NativeLibrary.TryGetExport(module,$"fp32_{w}_{n}_{(skew?1:0)}",out var fn);
        ops[1]=changed?Bind(fn):ops[0];
        IntPtr standard=bench.Sym("cblas_sgemm");
        ops[3]=()=>((delegate* unmanaged[Cdecl]<int,int,int,int,int,int,float,float*,int,float*,int,float,float*,int,void>)standard)
          (101,111,111,n,w,n,1,a.data,n,b.data,w,0,c.data,w);
        IntPtr createS=bench.Sym("mkl_cblas_jit_create_sgemm");
        status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,float,int,int,float,int,int>)createS)
          (&handle,101,111,111,n,w,n,1,n,w,0,w);
        if(status==0 && handle!=IntPtr.Zero){
          IntPtr jit=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)bench.Sym("mkl_jit_get_sgemm_ptr"))(handle);
          if(jit==IntPtr.Zero)throw new Exception("Missing JIT kernel");
          var plan=handle;
          ops[2]=()=>((delegate* unmanaged[Cdecl]<IntPtr,float*,float*,float*,void>)jit)(plan,a.data,b.data,c.data);
        }else if(status==1)ops[2]=ops[3];
        else throw new Exception("SGEMM JIT creation error "+status);
        x=new Buffer8(n*n,1,dp[0]);y=new Buffer8(n*w,1,dp[1]);z=new Buffer8(n*w,1,dp[2]);
        for(int i=0;i<n*n;i++)x.data[i]=a.data[i];
        for(int i=0;i<n*w;i++)y.data[i]=b.data[i];
        xh=x.Hash();yh=y.Hash();
        var fp64=NativeLibrary.GetExport(module,$"fp64_{w}_{n}");
        ops[4]=()=>((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)fp64)(x.data,y.data,z.data);
      }
      void Guards(){
        c.Guards();z?.Guards();
        if(!ah.AsSpan().SequenceEqual(a.Hash())||!bh.AsSpan().SequenceEqual(b.Hash())||
           (!train&&(!xh.AsSpan().SequenceEqual(x.Hash())||!yh.AsSpan().SequenceEqual(y.Hash()))))
          throw new Exception("Input modified");
      }
      for(int m=0;m<ops.Length;m++){
        bool wide=!train&&m==4;
        if(wide)new Span<double>(z.data,n*w).Fill(double.NaN);
        else new Span<float>(c.data,n*w).Fill(float.NaN);
        ops[m]();
        double e=0,d=0;
        for(int i=0;i<n*w;i++){
          double v=wide?z.data[i]:c.data[i];
          if(!double.IsFinite(v) ||
             ((train||m<2)&&BitConverter.SingleToInt32Bits(c.data[i])!=BitConverter.SingleToInt32Bits(truth[i])) ||
             (wide&&BitConverter.DoubleToInt64Bits(v)!=BitConverter.DoubleToInt64Bits(exact[i])))
            throw new Exception($"Mismatch w={w} n={n} method={m} i={i}");
          double delta=v-exact[i];
          e+=delta*delta;d+=exact[i]*exact[i];
        }
        errors[m]=Math.Sqrt(e/d);
        if(!(errors[m]<1e-5))throw new Exception("Excess FP32 error");
        c.Guards();z?.Guards();
      }
      Guards();
      int rounds=train?16:10, slots=train?8:10;
      var order=new int[rounds];var ticks=new long[rounds*slots];
      var shuffle=new Random(2*seed+(skew?1:0));
      for(int i=0;i<rounds;i++)order[i]=i;
      for(int i=rounds-1;i>0;i--){
        int j=shuffle.Next(i+1);
        (order[i],order[j])=(order[j],order[i]);
      }
      foreach(var op in ops)Time4(op,2);
      int reps=1;
      while(reps<8192 && Time4(ops[0],reps)<Stopwatch.Frequency*0.00075)reps*=2;
      for(int r=0;r<rounds;r++)for(int j=0;j<slots;j++){
        int code=order[r],step=train?j:Math.Min(j,9-j);
        int m=(code+(code<ops.Length?step:ops.Length-1-step))%ops.Length;
        ticks[r*slots+j]=Time4(ops[m],reps);
      }
      bench?.Check();Guards();
      return new {n,w,seed,phase,status,changed,errors,reps,order,ticks};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)bench.destroy)(handle)!=0)
        throw new Exception("Intel JIT cleanup failed");
      GC.KeepAlive(a);GC.KeepAlive(b);GC.KeepAlive(c);
      GC.KeepAlive(x);GC.KeepAlive(y);GC.KeepAlive(z);
    }
  }
}
