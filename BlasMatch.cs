using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;
using System.Security.Cryptography;

public sealed unsafe class BlasMatch {
  // The two pinned Windows builds export SciPy-prefixed LP64 and ILP64 APIs.
  // Only BLAS integer widths change. Both routines use double precision.
  sealed class Native {
    readonly IntPtr handle,gemm,threads;
    readonly bool wide;
    readonly string config,core,hash;
    IntPtr Find(string name) =>
      NativeLibrary.GetExport(handle,"scipy_"+name+(wide?"64_":""));
    string Read(string name) =>
      Marshal.PtrToStringAnsi(((delegate* unmanaged[Cdecl]<IntPtr>)Find(name))());
    public Native(string path,bool ilp64){
      wide=ilp64;
      using(var stream=File.OpenRead(path))hash=Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();
      if(hash!=(wide?"6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5":
                      "eda834fef27c8bf45f616d7a00738db2e750c12421d15ab8a7b6fe250ab86892"))
        throw new InvalidDataException("Unexpected OpenBLAS binary");
      handle=NativeLibrary.Load(Path.GetFullPath(path));
      config=Read("openblas_get_config");core=Read("openblas_get_corename");
      if(config.Contains("USE64BITINT")!=wide)throw new InvalidDataException("Wrong BLAS integer width");
      gemm=Find("cblas_dgemm");threads=Find("openblas_get_num_threads");
      ((delegate* unmanaged[Cdecl]<int,void>)Find("openblas_set_num_threads"))(1);
      Verify();
    }
    [MethodImpl(MethodImplOptions.AggressiveOptimization)]
    public void Layout(int n,int mask,double[] a,double[] b,double[] c){
      if(wide)throw new InvalidOperationException("LP64 layout control only");
      bool at=(mask&1)!=0,bt=(mask&2)!=0,ct=(mask&4)!=0;
      int ldb=bt?n:8;
      var call=(delegate* unmanaged[Cdecl]<int,int,int,int,int,int,double,double*,int,double*,int,double,double*,int,void>)gemm;
      fixed(double* x=a,y=b,z=c){
        if(ct)call(101,bt?111:112,at?111:112,8,n,n,1,y,ldb,x,n,0,z,n);
        else call(101,at?112:111,bt?112:111,n,8,n,1,x,n,y,ldb,0,z,8);
      }
    }
    public void Verify(){
      if(((delegate* unmanaged[Cdecl]<int>)threads)()!=1)throw new Exception("OpenBLAS thread count changed");
    }
    public object Info(){
      Verify();return new {config,core,hash,threads=1,ilp64=wide};
    }
    [MethodImpl(MethodImplOptions.AggressiveOptimization)]
    public void Run(int n,int width,double[] a,double[] b,double[] c){
      fixed(double* x=a,y=b,z=c){
        // CblasRowMajor, CblasNoTrans, CblasNoTrans, alpha=1, beta=0.
        if(wide)
          ((delegate* unmanaged[Cdecl]<int,int,int,long,long,long,double,double*,long,double*,long,double,double*,long,void>)gemm)
            (101,111,111,n,width,n,1,x,n,y,width,0,z,width);
        else
          ((delegate* unmanaged[Cdecl]<int,int,int,int,int,int,double,double*,int,double*,int,double,double*,int,void>)gemm)
            (101,111,111,n,width,n,1,x,n,y,width,0,z,width);
      }
    }
  }

  readonly Native lp,ilp;
  public BlasMatch(string lp64,string ilp64){
    if(!Avx.IsSupported || !Fma.IsSupported || !Environment.Is64BitProcess)
      throw new PlatformNotSupportedException("Need a 64-bit AVX/FMA process");
    lp=new Native(lp64,false);ilp=new Native(ilp64,true);
  }
  public object Info()=>new[]{lp.Info(),ilp.Info()};
  static double Time(Action f,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int k=0;k<reps;k++)f();
    return (Stopwatch.GetTimestamp()-start)*1000.0/Stopwatch.Frequency/reps;
  }
  // Prearranged data. Bits 0,1,2 mark physically transposed A, B and C.
  // For transposed output compute B^T A^T. No transposition is timed.
  public object Layouts(int n,int seed,bool integral){
    if(n<4 || n>2048 || n%4!=0)throw new ArgumentException("Invalid size");
    var rng=new Random(seed);
    double Next()=>integral?rng.Next(-7,8):rng.NextDouble()*2-1;
    var a=new double[n*n];var at=new double[n*n];var b=new double[n*8];var bt=new double[n*8];
    var c=new double[n*8];var truth=new double[n*8];
    for(int i=0;i<n;i++)for(int j=0;j<n;j++)a[i*n+j]=at[j*n+i]=Next();
    for(int i=0;i<n;i++)for(int k=0;k<8;k++)b[i*8+k]=bt[k*n+i]=Next();
    if(integral){
      for(int i=0;i<n;i++)for(int j=0;j<n;j++)for(int k=0;k<8;k++)
        truth[i*8+k]+=a[i*n+j]*b[8*j+k];
    }else ThinDirect8.Multiply(n,a,b,truth);
    var f=new Action[9];var err=new double[9];
    f[0]=()=>ThinDirect8.Multiply(n,a,b,c);
    for(int mask=0;mask<8;mask++){
      int code=mask;
      var left=(code&1)==0?a:at;var right=(code&2)==0?b:bt;
      f[mask+1]=()=>lp.Layout(n,code,left,right,c);
    }
    for(int m=0;m<9;m++){
      Array.Fill(c,double.NaN);f[m]();
      double e=0,s=0;
      for(int i=0;i<n;i++)for(int k=0;k<8;k++){
        double got=c[m>=5?k*n+i:i*8+k],want=truth[i*8+k];
        if(!double.IsFinite(got) || (integral && got!=want))throw new Exception("Layout mismatch");
        double d=got-want;e+=d*d;s+=want*want;
      }
      err[m]=Math.Sqrt(e/s);
      if(!(err[m]<1e-11))throw new Exception("Layout error");
    }
    lp.Verify();
    if(integral)return true;
    int reps=1;
    foreach(Action g in f)Time(g,2);
    while(Time(f[0],reps)*reps<1.6 && reps<4096)reps*=2;
    var ms=new double[9][];var med=new double[9];
    for(int i=0;i<9;i++)ms[i]=new double[18];
    for(int r=0;r<18;r++)for(int j=0;j<9;j++){
      bool flip=(r>=9)^(seed%2==0);
      int i=(4*r+(flip?8-j:j))%9;
      ms[i][r]=Time(f[i],reps);
    }
    for(int i=0;i<9;i++){
      var x=(double[])ms[i].Clone();Array.Sort(x);
      med[i]=(x[8]+x[9])/2;
    }
    lp.Verify();
    return new {n,seed,ms,med,reps,err};
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void CopyBatch(Native lib,int n,double[] a,double[][] b,double[][] c,double[] wb,double[] wc){
    int width=8*b.Length;
    for(int p=0;p<b.Length;p++){
      var src=b[p];
      for(int i=0;i<n;i++)src.AsSpan(i*8,8).CopyTo(wb.AsSpan(i*width+p*8,8));
    }
    lib.Run(n,width,a,wb,wc);
    for(int p=0;p<c.Length;p++){
      var dst=c[p];
      for(int i=0;i<n;i++)wc.AsSpan(i*width+p*8,8).CopyTo(dst.AsSpan(i*8,8));
    }
  }
  public object Measure(int n,int count,int seed,bool integral,bool conversions){
    if(n<4 || n>2048 || n%4!=0 || (count!=2 && count!=8 && count!=(conversions?4:1)))
      throw new ArgumentException("Invalid size or batch count");
    int width=8*count;
    var rng=new Random(seed);
    double Next()=>integral?rng.Next(-7,8):rng.NextDouble()*2-1;
    var a=new double[n*n];var b=new double[count][];var c=new double[count][];
    var reference=new double[count][];var wb=new double[n*width];var wc=new double[n*width];
    for(int i=0;i<a.Length;i++)a[i]=Next();
    for(int p=0;p<count;p++){
      b[p]=new double[8*n];c[p]=new double[8*n];reference[p]=new double[8*n];
      for(int j=0;j<n;j++)for(int k=0;k<8;k++)
        wb[j*width+8*p+k]=b[p][8*j+k]=Next();
      if(integral){
        for(int i=0;i<n;i++)for(int j=0;j<n;j++)for(int k=0;k<8;k++)
          reference[p][8*i+k]+=a[i*n+j]*b[p][8*j+k];
      }else ThinDirect8.Multiply(n,a,b[p],reference[p]);
    }
    Action[] f={
      ()=>{for(int p=0;p<count;p++)ThinDirect8.Multiply(n,a,b[p],c[p]);},
      ()=>{for(int p=0;p<count;p++)lp.Run(n,8,a,b[p],c[p]);},
      ()=>{for(int p=0;p<count;p++)ilp.Run(n,8,a,b[p],c[p]);},
      ()=>lp.Run(n,width,a,wb,wc),()=>ilp.Run(n,width,a,wb,wc)
    };
    if(conversions){
      f[1]=()=>CopyBatch(lp,n,a,b,c,wb,wc);
      f[2]=()=>CopyBatch(ilp,n,a,b,c,wb,wc);
    }
    int methods=count==1?3:5;
    int rounds=methods==3?18:20;
    var err=new double[methods];
    for(int m=0;m<methods;m++){
      Array.Fill(wc,double.NaN);
      if(conversions && (m==1 || m==2))Array.Fill(wb,double.NaN);
      foreach(var z in c)Array.Fill(z,double.NaN);
      f[m]();
      for(int p=0;p<count;p++){
        double e=0,s=0;
        for(int i=0;i<n;i++)for(int k=0;k<8;k++){
          double got=m<3?c[p][8*i+k]:wc[i*width+8*p+k],want=reference[p][8*i+k];
          if(!double.IsFinite(got) || (integral && got!=want))
            throw new Exception("Wrong output at "+m+"/"+p+"/"+i+"/"+k);
          double d=got-want;e+=d*d;s+=want*want;
        }
        err[m]=Math.Max(err[m],Math.Sqrt(e/s));
        if(!(err[m]<1e-11))throw new Exception("Relative error above tolerance");
      }
    }
    lp.Verify();ilp.Verify();
    if(integral)return true;
    // Every method gets each timing slot equally often in both directions.
    int reps=1;
    for(int i=0;i<methods;i++)Time(f[i],2);
    while(Time(f[0],reps)*reps<1.6 && reps<4096)reps*=2;
    var ms=new double[methods][];var med=new double[methods];
    for(int i=0;i<methods;i++)ms[i]=new double[rounds];
    for(int r=0;r<rounds;r++)for(int j=0;j<methods;j++){
      bool reverse=(r>=rounds/2)^(seed%2==0);
      int i=(2*r+(reverse?methods-1-j:j))%methods;
      ms[i][r]=Time(f[i],reps);
    }
    for(int i=0;i<methods;i++){
      var x=(double[])ms[i].Clone();Array.Sort(x);
      med[i]=(x[rounds/2-1]+x[rounds/2])/2;
    }
    lp.Verify();ilp.Verify();
    return new {n,count,seed,reps,med,ms,err};
  }
}
