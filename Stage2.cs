using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

public sealed unsafe partial class MklMatch {
  // Buffer8 in Stage1.cs provides pinned, guarded, phase-controlled buffers.
  public object Stage2(IntPtr module,int w,int n,bool skew,bool rotate) {
    if(n<6||n>8192)throw new ArgumentOutOfRangeException(nameof(n));
    if(w is not (4 or 12 or 16 or 32))throw new ArgumentOutOfRangeException(nameof(w));
    Check();
    int count=rotate?(3145728+n*n-1)/(n*n):1;
    int seed=290731+20000*w+n+(rotate?10000:0);
    var rng=new Random(seed);
    var phase=skew?new[]{8,24,56}:new[]{0,0,0};
    var a=new Buffer8(n*n,count,phase[0]);
    var b=new Buffer8(w*n,count,phase[1]);
    var c=new Buffer8(w*n,count,phase[2]);
    for(int k=0;k<count;k++){
      for(int i=0;i<n*n;i++)a.data[k*a.stride+i]=2*rng.NextDouble()-1;
      for(int i=0;i<n*w;i++)b.data[k*b.stride+i]=2*rng.NextDouble()-1;
    }
    var savedA=a.Hash();var savedB=b.Hash();
    var kernel=NativeLibrary.GetExport(module,"stage2_"+w+"_"+n);
    Action native=()=>{
      for(int k=0;k<count;k++)
        ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)kernel)
          (a.data+k*a.stride,b.data+k*b.stride,c.data+k*c.stride);
    };
    void Clear(){
      for(int k=0;k<count;k++)new Span<double>(c.data+k*c.stride,w*n).Fill(double.NaN);
    }
    void VerifyBuffers(){
      c.Guards();
      if(!savedA.AsSpan().SequenceEqual(a.Hash())||!savedB.AsSpan().SequenceEqual(b.Hash()))
        throw new Exception("Input or guard modified");
    }
    var truth=new double[count*w*n];
    Clear();native();
    for(int k=0;k<count;k++)for(int i=0;i<n;i++){
      int baseOut=(k*n+i)*w;
      for(int j=0;j<n;j++){
        double v=a.data[k*a.stride+i*n+j];
        double* row=b.data+k*b.stride+w*j;
        for(int lane=0;lane<w;lane++)
          truth[baseOut+lane]=Math.FusedMultiplyAdd(v,row[lane],truth[baseOut+lane]);
      }
      for(int lane=0;lane<w;lane++){
        double expected=truth[baseOut+lane],actual=c.data[k*c.stride+w*i+lane];
        if(!double.IsFinite(expected)||BitConverter.DoubleToInt64Bits(actual)!=BitConverter.DoubleToInt64Bits(expected))
          throw new Exception("Native mismatch at "+w+" x "+n+" / "+i+" / "+lane);
      }
    }
    VerifyBuffers();
    IntPtr handle=IntPtr.Zero;
    int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
      (&handle,101,111,111,n,w,n,1,n,w,0,w);
    if(status!=0 && status!=1)throw new Exception("Intel JIT error "+status);
    try{
      Action intel;
      if(status==0){
        if(handle==IntPtr.Zero)throw new Exception("Missing Intel plan");
        IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
        if(fn==IntPtr.Zero)throw new Exception("Missing Intel kernel");
        IntPtr plan=handle;
        intel=()=>{
          for(int k=0;k<count;k++)
            ((delegate* unmanaged[Cdecl]<IntPtr,double*,double*,double*,void>)fn)
              (plan,a.data+k*a.stride,b.data+k*b.stride,c.data+k*c.stride);
        };
      }else{
        // Keep ordinary DGEMM in a separate stratum if the JIT declined.
        intel=()=>{
          for(int k=0;k<count;k++)
            ((delegate* unmanaged[Cdecl]<int,int,int,int,int,int,double,double*,int,double*,int,double,double*,int,void>)gemm)
              (101,111,111,n,w,n,1,a.data+k*a.stride,n,b.data+k*b.stride,w,0,c.data+k*c.stride,w);
        };
      }
      Clear();intel();
      double err=0;
      for(int k=0;k<count;k++){
        double e=0,d=0;
        for(int i=0;i<w*n;i++){
          double v=truth[k*n*w+i],diff=c.data[k*c.stride+i]-v;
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
      while(reps<8192 && Math.Min(Sample(native,reps),Sample(intel,reps))<Stopwatch.Frequency*0.0008)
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
      return new {w,n,seed,rotate,count,phase,status,err,reps,order,ticks};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("Intel JIT cleanup failed");
      GC.KeepAlive(a);GC.KeepAlive(b);GC.KeepAlive(c);
    }
  }
}
