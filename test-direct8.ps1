$ErrorActionPreference='Stop'
$src=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Direct8.cs') -Raw
$test=@'
public static class CheckDirect8 {
  static void Reject<T>(Action f) where T:Exception {
    try {f();} catch(T){return;}
    throw new Exception("Invalid call accepted");
  }
  public static int Run(){
    var rng=new Random(4573);
    int total=0;
    foreach(int n in new int[]{1,2,3,4,5,7,8,9,12,16,24,31,32,64,127,128,255,256,512,1024}){
      var a=new double[n*n];var b=new double[8*n];var c=new double[8*n];
      for(int i=0;i<a.Length;i++)a[i]=rng.NextDouble()*2-1;
      for(int i=0;i<b.Length;i++)b[i]=rng.NextDouble()*2-1;
      var ac=(double[])a.Clone();var bc=(double[])b.Clone();
      Array.Fill(c,double.NaN);
      ThinDirect8.Multiply(n,a,b,c);
      for(int i=0;i<n;i++)for(int k=0;k<8;k++){
        double x=0;
        for(int j=0;j<n;j++)x=Math.FusedMultiplyAdd(ac[n*i+j],bc[8*j+k],x);
        if(BitConverter.DoubleToInt64Bits(x)!=BitConverter.DoubleToInt64Bits(c[8*i+k]))
          throw new Exception("Mismatch, n="+n);
        total++;
      }
      if(!a.AsSpan().SequenceEqual(ac) || !b.AsSpan().SequenceEqual(bc))
        throw new Exception("Input mutated");
    }
    var m=new double[64];var p=new double[64];var dest=new double[64];
    Reject<ArgumentNullException>(()=>ThinDirect8.Multiply(8,null,p,dest));
    Reject<ArgumentNullException>(()=>ThinDirect8.Multiply(8,m,null,dest));
    Reject<ArgumentNullException>(()=>ThinDirect8.Multiply(8,m,p,null));
    Reject<ArgumentOutOfRangeException>(()=>ThinDirect8.Multiply(0,m,p,dest));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(int.MaxValue,m,p,dest));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(8,new double[63],p,dest));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(8,m,new double[63],dest));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(8,m,p,new double[65]));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(8,m,p,m));
    Reject<ArgumentException>(()=>ThinDirect8.Multiply(8,m,p,p));
    return total;
  }
}
'@
Add-Type -TypeDefinition ($src + [Environment]::NewLine + $test) -CompilerOptions '/unsafe','/optimize+'
Write-Host ([CheckDirect8]::Run()) 'bitwise output comparisons and 10 invalid calls passed.'
