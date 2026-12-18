using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;
using System.Security.Cryptography;
using System.Text;

public sealed unsafe partial class MklMatch {
  readonly IntPtr lib,gemm,create,get,destroy,maxThreads;
  readonly string version;
  IntPtr Sym(string s)=>NativeLibrary.GetExport(lib,s);
  public MklMatch(string dir){
    if(!Environment.Is64BitProcess || !Avx2.IsSupported || !Fma.IsSupported)
      throw new PlatformNotSupportedException("Requires 64-bit AVX2 and FMA");
    dir=Path.GetFullPath(dir);
    foreach(var item in new (string file,string digest)[]{
      ("libimalloc.dll","41d8ff1080665d43cee3e45324f6260bf5974e1e5e156176bf3a61d66f874d12"),
      ("mkl_avx2.3.dll","67cab4a9116a8d49e325e3c43366799f2eb7f728538d4567c966b4f70997e0ca"),
      ("mkl_core.3.dll","a4b62a78efc4d0ae438b3cfbbc2e319804a915eed039a1aa423619db656a35e8"),
      ("mkl_rt.3.dll","ff7cacadfa4bfe7720b97da6d9e1514ff8764e09715b7cb9d71a013ea7dfd38c"),
      ("mkl_sequential.3.dll","efdb8987a11cb64c39e8cbd85a943ec3ab3a5e32cfb5a2f3529a7a134165f778"),
    }){
      using var s=File.OpenRead(Path.Combine(dir,item.file));
      if(!Convert.ToHexString(SHA256.HashData(s)).Equals(item.digest,StringComparison.OrdinalIgnoreCase))
        throw new InvalidDataException("Unexpected binary "+item.file);
    }
    lib=NativeLibrary.Load(Path.Combine(dir,"mkl_rt.3.dll"));
    if(((delegate* unmanaged[Cdecl]<int,int>)Sym("MKL_Set_Threading_Layer"))(1)!=1 ||
       ((delegate* unmanaged[Cdecl]<int,int>)Sym("MKL_Set_Interface_Layer"))(0)!=0)
      throw new Exception("Cannot select sequential LP64");
    maxThreads=Sym("MKL_Get_Max_Threads");
    Check();
    byte* v=stackalloc byte[512];
    ((delegate* unmanaged[Cdecl]<byte*,int,void>)Sym("MKL_Get_Version_String"))(v,512);
    version=Marshal.PtrToStringAnsi((IntPtr)v);
    gemm=Sym("cblas_dgemm");
    create=Sym("mkl_cblas_jit_create_dgemm");
    get=Sym("mkl_jit_get_dgemm_ptr");
    destroy=Sym("mkl_jit_destroy");
  }
  void Check(){
    if(((delegate* unmanaged[Cdecl]<int>)maxThreads)()!=1)throw new Exception("Thread count changed");
  }
  public object Info(){
    Check();
    return new {version,threads=1,layer="sequential",abi="LP64"};
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Dgemm(int n,double[] a,double[] b,double[] c){
    fixed(double* x=a,y=b,z=c)
      ((delegate* unmanaged[Cdecl]<int,int,int,int,int,int,double,double*,int,double*,int,double,double*,int,void>)gemm)
        (101,111,111,n,8,n,1,x,n,y,8,0,z,8);
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Created(IntPtr fn,IntPtr handle,double[] a,double[] b,double[] c){
    fixed(double* x=a,y=b,z=c)
      ((delegate* unmanaged[Cdecl]<IntPtr,double*,double*,double*,void>)fn)(handle,x,y,z);
  }
  // A plan lives for one batch only, including creation and destruction.
  void LifetimeBatch(int n,double[] a,double[][] b,double[][] c){
    IntPtr handle=IntPtr.Zero;
    int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
      (&handle,101,111,111,n,8,n,1,n,8,0,8);
    if(status!=0 || handle==IntPtr.Zero){
      if(status==1 && handle!=IntPtr.Zero)((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle);
      throw new Exception("JIT required for lifetime test");
    }
    try{
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("No kernel pointer");
      for(int k=0;k<b.Length;k++)Created(fn,handle,a,b[k],c[k]);
    }finally{
      if(((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("MKL JIT cleanup failed");
    }
  }
  public object Lifetime(int n,int seed,int uses){
    if(n<4 || n>2048 || n%4!=0 || uses<1 || uses>128)throw new ArgumentException();
    var rng=new Random(seed);
    var a=new double[n*n];var b=new double[uses][];var c=new double[uses][];
    var truth=new double[uses][];
    for(int i=0;i<a.Length;i++)a[i]=rng.NextDouble()*2-1;
    for(int k=0;k<uses;k++){
      b[k]=new double[8*n];c[k]=new double[8*n];truth[k]=new double[8*n];
      for(int j=0;j<8*n;j++)b[k][j]=rng.NextDouble()*2-1;
      ThinDirect8.Multiply(n,a,b[k],truth[k]);
    }
    Action[] methods={
      ()=>{for(int k=0;k<uses;k++)ThinDirect8.Multiply(n,a,b[k],c[k]);},
      ()=>{for(int k=0;k<uses;k++)Dgemm(n,a,b[k],c[k]);},
      ()=>LifetimeBatch(n,a,b,c)
    };
    var err=new double[3];
    Check();
    for(int m=0;m<3;m++){
      foreach(var output in c)Array.Fill(output,double.NaN);
      methods[m]();
      for(int k=0;k<uses;k++){
        double e=0,norm=0;
        for(int j=0;j<8*n;j++){
          double x=c[k][j],y=truth[k][j];
          e+=(x-y)*(x-y);norm+=y*y;
        }
        err[m]=Math.Max(err[m],Math.Sqrt(e/norm));
        if(!(err[m]<1e-11))throw new Exception("Lifetime output mismatch");
      }
    }
    int reps=1;
    while(Time(methods[0],reps)*reps<0.45 && reps<64)reps*=2;
    var ms=new double[3][];var med=new double[3];
    for(int i=0;i<3;i++)ms[i]=new double[12];
    for(int r=0;r<12;r++)for(int j=0;j<3;j++){
      bool reverse=(r>=6)^(seed%2==0);
      int m=(r+(reverse?2-j:j))%3;
      ms[m][r]=Time(methods[m],reps);
    }
    for(int m=0;m<3;m++){
      var x=(double[])ms[m].Clone();Array.Sort(x);med[m]=(x[5]+x[6])/2;
    }
    Check();
    return new {n,seed,uses,reps,ms,med,err};
  }
  static double Time(Action f,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int k=0;k<reps;k++)f();
    return (Stopwatch.GetTimestamp()-start)*1000.0/Stopwatch.Frequency/reps;
  }

  public object Measure(int n,int seed,bool rotate,bool integral){
    if(n<4 || n>2048 || n%4!=0 || (rotate && n<256))
      throw new ArgumentException("Expected a multiple of four, 4..2048, rotation starts at 256");
    // At least 24 MiB of matrix entries in the rotating trial.
    int count=rotate?(3145728+n*n-1)/(n*n):1;
    var rng=new Random(seed);
    double Next()=>integral?rng.Next(-7,8):rng.NextDouble()*2-1;
    var a=new double[count][];var b=new double[count][];var c=new double[count][];
    for(int k=0;k<count;k++){
      a[k]=new double[n*n];b[k]=new double[n*8];c[k]=new double[n*8];
      for(int i=0;i<n*n;i++)a[k][i]=Next();
      for(int i=0;i<n*8;i++)b[k][i]=Next();
    }
    Check();
    IntPtr handle=IntPtr.Zero;
    long start=Stopwatch.GetTimestamp();
    int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
      (&handle,101,111,111,n,8,n,1,n,8,0,8);
    if((status!=0 && status!=1)||handle==IntPtr.Zero)throw new Exception("MKL JIT creation failed");
    try{
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("No kernel pointer");
      double createMs=(Stopwatch.GetTimestamp()-start)*1000.0/Stopwatch.Frequency;
      return Compare(n,seed,rotate,integral,a,b,c,handle,fn,status,createMs);
    }finally{
      if(((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("MKL JIT cleanup failed");
    }
  }
  object Compare(int n,int seed,bool rotate,bool integral,double[][] a,double[][] b,double[][] c,
                 IntPtr handle,IntPtr fn,int status,double createMs){
    int count=a.Length;
    var truth=new double[count][];
    for(int k=0;k<count;k++){
      truth[k]=new double[8*n];
      if(integral){
        for(int i=0;i<n;i++)for(int j=0;j<n;j++)for(int p=0;p<8;p++)
          truth[k][8*i+p]+=a[k][i*n+j]*b[k][8*j+p];
      }else ThinDirect8.Multiply(n,a[k],b[k],truth[k]);
    }
    Action[] methods={
      ()=>{for(int k=0;k<count;k++)ThinDirect8.Multiply(n,a[k],b[k],c[k]);},
      ()=>{for(int k=0;k<count;k++)Dgemm(n,a[k],b[k],c[k]);},
      ()=>{for(int k=0;k<count;k++)Created(fn,handle,a[k],b[k],c[k]);}
    };
    var err=new double[3];
    for(int m=0;m<3;m++){
      foreach(var output in c)Array.Fill(output,double.NaN);
      methods[m]();
      for(int k=0;k<count;k++){
        double e=0,norm=0;
        for(int j=0;j<n*8;j++){
          double x=c[k][j],y=truth[k][j];
          if(!double.IsFinite(x) || (integral && x!=y))throw new Exception("Wrong output");
          e+=(x-y)*(x-y);norm+=y*y;
        }
        err[m]=Math.Max(err[m],Math.Sqrt(e/norm));
        if(!(err[m]<1e-11))throw new Exception("Tolerance exceeded");
      }
    }
    Check();
    if(integral)return true;
    foreach(var f in methods)Time(f,2);
    int reps=1;
    while(Time(methods[0],reps)*reps<2 && reps<4096)reps*=2;
    var ms=new double[3][];var med=new double[3];
    for(int m=0;m<3;m++)ms[m]=new double[18];
    for(int r=0;r<18;r++)for(int j=0;j<3;j++){
      bool reverse=(r>=9)^(seed%2==0);
      int m=(r+(reverse?2-j:j))%3;
      ms[m][r]=Time(methods[m],reps)/count;
    }
    for(int m=0;m<3;m++){
      var sorted=(double[])ms[m].Clone();Array.Sort(sorted);
      med[m]=(sorted[8]+sorted[9])/2;
    }
    Check();
    return new {n,seed,rotate,count,status,createMs,reps,ms,med,err};
  }
}
