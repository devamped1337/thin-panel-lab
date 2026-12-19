using System;
using System.Diagnostics;

public static class Tune8 {
  static double Time(Action<double[],double[],double[]> f,double[] a,double[] b,double[] c,int reps){
    long start=Stopwatch.GetTimestamp();
    for(int i=0;i<reps;i++)f(a,b,c);
    return (Stopwatch.GetTimestamp()-start)*1000.0/Stopwatch.Frequency/reps;
  }
  public static object Run(int n,int seed){
    var methods=Tuned8.Candidates(n);
    var rng=new Random(seed);
    var a=new double[n*n];var b=new double[n*8];var c=new double[n*8];var refc=new double[n*8];
    for(int i=0;i<a.Length;i++)a[i]=rng.NextDouble()*2-1;
    for(int i=0;i<b.Length;i++)b[i]=rng.NextDouble()*2-1;
    ThinDirect8.Multiply(n,a,b,refc);
    foreach(var f in methods){
      Array.Fill(c,double.NaN);
      f(a,b,c);
      for(int i=0;i<c.Length;i++)if(BitConverter.DoubleToInt64Bits(c[i])!=BitConverter.DoubleToInt64Bits(refc[i]))
        throw new Exception("Training output mismatch");
      Time(f,a,b,c,2);
    }
    int reps=1;
    while(Time(methods[0],a,b,c,reps)*reps<1.2 && reps<4096)reps*=2;
    int len=methods.Length;
    var ms=new double[len][];
    for(int i=0;i<len;i++)ms[i]=new double[len];
    for(int r=0;r<len;r++)for(int j=0;j<len;j++){
      int m=(5*r+((seed&1)==0?len-1-j:j))%len;
      ms[m][r]=Time(methods[m],a,b,c,reps);
    }
    return new {n,seed,reps,ms};
  }
}
