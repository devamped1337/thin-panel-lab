using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

public sealed unsafe partial class MklMatch {
  // Each matrix has a full cache line of guards on both sides, including
  // when the active data starts late in a line. All strides preserve phase.
  sealed class Buffer8 {
    readonly double[] storage;
    readonly int start, length, count;
    public readonly int stride;
    public readonly double* data;
    const double Guard = -1.032456789e230;
    public Buffer8(int length,int count,int phase) {
      this.length=length;this.count=count;
      stride=((length+7)&~7)+16;
      storage=GC.AllocateArray<double>(checked(count*stride+16),pinned:true);
      Array.Fill(storage,Guard);
      fixed(double* p=storage){
        start=8+((phase-(int)((nuint)p&63)+64)&63)/8;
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

  public object Stage1(IntPtr module,int n,bool skew,bool rotate) {
    if(n<6||n>8192)throw new ArgumentOutOfRangeException(nameof(n));
    Check();
    int count=rotate?(3145728+n*n-1)/(n*n):1;
    int seed=183091+n+(rotate?10000:0);
    var rng=new Random(seed);
    var phase=skew?new[]{8,24,56}:new[]{0,0,0};
    var a=new Buffer8(n*n,count,phase[0]);
    var b=new Buffer8(8*n,count,phase[1]);
    var c=new Buffer8(8*n,count,phase[2]);
    for(int k=0;k<count;k++){
      for(int i=0;i<n*n;i++)a.data[k*a.stride+i]=2*rng.NextDouble()-1;
      for(int i=0;i<n*8;i++)b.data[k*b.stride+i]=2*rng.NextDouble()-1;
    }
    var savedA=a.Hash();var savedB=b.Hash();
    var kernel=NativeLibrary.GetExport(module,"stage1_"+n);
    Action native=()=>{
      for(int k=0;k<count;k++)
        ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)kernel)
          (a.data+k*a.stride,b.data+k*b.stride,c.data+k*c.stride);
    };
    void Clear(){
      for(int k=0;k<count;k++)new Span<double>(c.data+k*c.stride,8*n).Fill(double.NaN);
    }
    void VerifyBuffers(){
      c.Guards();
      if(!savedA.AsSpan().SequenceEqual(a.Hash())||!savedB.AsSpan().SequenceEqual(b.Hash()))
        throw new Exception("Input or guard modified");
    }
    var truth=new double[count*8*n];
    Clear();native();
    for(int k=0;k<count;k++)for(int i=0;i<n;i++)for(int lane=0;lane<8;lane++){
      double v=0;
      for(int j=0;j<n;j++)
        v=Math.FusedMultiplyAdd(a.data[k*a.stride+i*n+j],b.data[k*b.stride+8*j+lane],v);
      truth[k*8*n+8*i+lane]=v;
      if(!double.IsFinite(v)||BitConverter.DoubleToInt64Bits(c.data[k*c.stride+8*i+lane])!=BitConverter.DoubleToInt64Bits(v))
        throw new Exception("Native result mismatch at "+n+" / "+i+" / "+lane);
    }
    VerifyBuffers();
    IntPtr handle=IntPtr.Zero;
    int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
      (&handle,101,111,111,n,8,n,1,n,8,0,8);
    if(status!=0 && status!=1)throw new Exception("Intel JIT error "+status);
    try{
      if(status==1)return new {n,seed,rotate,count,phase,status};
      if(handle==IntPtr.Zero)throw new Exception("Missing Intel plan");
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("Missing Intel kernel");
      IntPtr plan=handle;
      Action intel=()=>{
        for(int k=0;k<count;k++)
          ((delegate* unmanaged[Cdecl]<IntPtr,double*,double*,double*,void>)fn)
            (plan,a.data+k*a.stride,b.data+k*b.stride,c.data+k*c.stride);
      };
      Clear();intel();
      double err=0;
      for(int k=0;k<count;k++){
        double e=0,d=0;
        for(int i=0;i<8*n;i++){
          double v=truth[k*n*8+i],diff=c.data[k*c.stride+i]-v;
          e+=diff*diff;d+=v*v;
        }
        err=Math.Max(err,Math.Sqrt(e/d));
        if(!(err<1e-11))throw new Exception("Intel mismatch at "+n);
      }
      VerifyBuffers();
      int[] order={0,1,0,1,0,1,0,1,0,1,0,1,2,3,2,3};
      var shuffle=new Random(2*seed+(skew?1:0));
      for(int i=15;i>0;i--){
        int j=shuffle.Next(i+1);
        (order[i],order[j])=(order[j],order[i]);
      }
      var ticks=new long[64];
      static long Sample(Action op,int reps){
        long start=Stopwatch.GetTimestamp();
        for(int i=0;i<reps;i++)op();
        return Stopwatch.GetTimestamp()-start;
      }
      Check();
      Sample(native,3);Sample(intel,3);
      int reps=1;
      while(reps<8192 && Math.Min(Sample(native,reps),Sample(intel,reps))<Stopwatch.Frequency*0.0013)
        reps*=2;
      for(int i=0;i<16;i++){
        Action x=native,y=order[i]<2?intel:native;
        if((order[i]&1)!=0)(x,y)=(y,x);
        ticks[4*i]=Sample(x,reps);
        ticks[4*i+1]=Sample(y,reps);
        ticks[4*i+2]=Sample(y,reps);
        ticks[4*i+3]=Sample(x,reps);
      }
      Check();VerifyBuffers();
      return new {n,seed,rotate,count,phase,status,err,reps,order,ticks};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("Intel JIT cleanup failed");
      GC.KeepAlive(a);GC.KeepAlive(b);GC.KeepAlive(c);
    }
  }
}
