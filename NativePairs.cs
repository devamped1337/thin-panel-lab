using System;

public sealed unsafe partial class MklMatch {
  // One block times ABBA or BAAB, equalizing mean sample position.
  // Half of the shuffled blocks secretly give both roles to the same delegate.
  public object NativePairs(int n,int seed,bool rotate,Native8 native){
    var mul=native.Bind(n);
    int count=rotate?(3145728+n*n-1)/(n*n):1;
    var a=new double[count][];var b=new double[count][];var c=new double[count][];
    var rng=new Random(seed);
    for(int k=0;k<count;k++){
      a[k]=new double[n*n];b[k]=new double[8*n];c[k]=new double[8*n];
      for(int i=0;i<a[k].Length;i++)a[k][i]=2*rng.NextDouble()-1;
      for(int i=0;i<b[k].Length;i++)b[k][i]=2*rng.NextDouble()-1;
    }
    Check();
    IntPtr handle=IntPtr.Zero;
    int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
      (&handle,101,111,111,n,8,n,1,n,8,0,8);
    if((status!=0 && status!=1)||handle==IntPtr.Zero)throw new Exception("JIT creation failed");
    try{
      if(status!=0)throw new Exception("Intel JIT fallback");
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("Missing Intel kernel");
      Action ours=()=>{for(int k=0;k<count;k++)mul(a[k],b[k],c[k]);};
      IntPtr plan=handle;
      Action intel=()=>{for(int k=0;k<count;k++)Created(fn,plan,a[k],b[k],c[k]);};
      foreach(var output in c)Array.Fill(output,double.NaN);
      ours();
      var expected=new double[8*n];
      for(int k=0;k<count;k++){
        ThinDirect8.Multiply(n,a[k],b[k],expected);
        for(int i=0;i<expected.Length;i++)
          if(!double.IsFinite(expected[i]) ||
             BitConverter.DoubleToInt64Bits(expected[i])!=BitConverter.DoubleToInt64Bits(c[k][i]))
            throw new Exception("Native mismatch");
        Array.Fill(c[k],double.NaN);
      }
      intel();
      double err=0;
      for(int k=0;k<count;k++){
        ThinDirect8.Multiply(n,a[k],b[k],expected);
        double e=0,d=0;
        for(int i=0;i<expected.Length;i++){
          double delta=c[k][i]-expected[i];
          e+=delta*delta;d+=expected[i]*expected[i];
        }
        err=Math.Max(err,Math.Sqrt(e/d));
        if(!(err<1e-11))throw new Exception("Intel mismatch");
      }
      var order=new int[48];
      var ms=new double[48][];
      for(int i=0;i<48;i++){order[i]=i%4;ms[i]=new double[4];}
      var shuffle=new Random(seed+2*n+(rotate?1:0));
      for(int i=47;i>0;i--){
        int j=shuffle.Next(i+1);
        (order[i],order[j])=(order[j],order[i]);
      }
      Time(ours,3);Time(intel,3);
      int reps=1;
      while(reps<4096 && Math.Min(Time(ours,reps),Time(intel,reps))*reps<2.5)reps*=2;
      Check();
      for(int i=0;i<48;i++){
        Action x=ours,y=order[i]<2?intel:ours;
        if((order[i]&1)!=0)(x,y)=(y,x);
        ms[i][0]=Time(x,reps)/count;
        ms[i][1]=Time(y,reps)/count;
        ms[i][2]=Time(y,reps)/count;
        ms[i][3]=Time(x,reps)/count;
      }
      Check();
      return new {n,seed,rotate,count,reps,status,err,order,ms};
    }finally{
      if(((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("Intel JIT cleanup failed");
    }
  }
}
