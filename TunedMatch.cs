using System;
using System.Diagnostics;

public sealed unsafe partial class MklMatch {
  public object TestPlans(int n,int seed,bool rotate,bool integral,bool stride=false){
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
      if(status!=0)throw new Exception("Intel JIT fallback");
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("No kernel pointer");
      double createMs=(Stopwatch.GetTimestamp()-start)*1000.0/Stopwatch.Frequency;
      return ComparePlans(n,seed,rotate,integral,a,b,c,handle,fn,status,createMs,stride);
    }finally{
      if(((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("MKL JIT cleanup failed");
    }
  }
  object ComparePlans(int n,int seed,bool rotate,bool integral,double[][] a,double[][] b,double[][] c,
                 IntPtr handle,IntPtr fn,int status,double createMs,bool stride){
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
      ()=>{for(int k=0;k<count;k++)Created(fn,handle,a[k],b[k],c[k]);},
      ()=>{for(int k=0;k<count;k++)Tuned8.Uniform(n,a[k],b[k],c[k]);},
      ()=>{for(int k=0;k<count;k++)Tuned8.Multiply(n,a[k],b[k],c[k]);}
    };
    if(stride)methods[1]=()=>{for(int k=0;k<count;k++)SixRows.Multiply(n,a[k],b[k],c[k]);};
    var err=new double[5];
    for(int m=0;m<5;m++){
      foreach(var output in c)Array.Fill(output,double.NaN);
      methods[m]();
      for(int k=0;k<count;k++){
        double e=0,norm=0;
        for(int j=0;j<n*8;j++){
          double x=c[k][j],y=truth[k][j];
          if(!double.IsFinite(x) || (integral && x!=y) ||
             (!integral && (m>=3 || (stride && m==1)) && BitConverter.DoubleToInt64Bits(x)!=BitConverter.DoubleToInt64Bits(y)))throw new Exception("Wrong output");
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
    var ms=new double[5][];var med=new double[5];
    for(int m=0;m<5;m++)ms[m]=new double[20];
    for(int r=0;r<20;r++)for(int j=0;j<5;j++){
      bool reverse=(r>=10)^(seed%2==0);
      int m=(2*r+(reverse?4-j:j))%5;
      ms[m][r]=Time(methods[m],reps)/count;
    }
    for(int m=0;m<5;m++){
      var sorted=(double[])ms[m].Clone();Array.Sort(sorted);
      med[m]=(sorted[9]+sorted[10])/2;
    }
    Check();
    return new {n,seed,rotate,count,status,createMs,reps,ms,med,err};
  }
}
