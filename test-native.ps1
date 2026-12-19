$ErrorActionPreference='Stop'
$src=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'Native8.cs')
$test=@'
public static class Native8Tests {
  static void Reject(Action f){
    try{f();}catch(ArgumentException){return;}
    throw new Exception("Invalid call accepted");
  }
  public static int Verify(string path){
    var lib=new Native8(path);
    Reject(()=>lib.Bind(12));
    Reject(()=>lib.Bind(64,"unknown"));
    var rng=new Random(48888);
    int checkedValues=0;
    foreach(int n in new int[]{64,128,256,504,512,1000,1024,1536}){
      var a=new double[n*n];var b=new double[n*8];var c=new double[n*8];
      for(int i=0;i<a.Length;i++)a[i]=rng.NextDouble()*2-1;
      for(int i=0;i<b.Length;i++)b[i]=rng.NextDouble()*2-1;
      var savedA=(double[])a.Clone();var savedB=(double[])b.Clone();
      var expected=new double[n*8];
      for(int i=0;i<n;i++)for(int lane=0;lane<8;lane++){
        double sum=0;
        for(int j=0;j<n;j++)sum=Math.FusedMultiplyAdd(a[i*n+j],b[8*j+lane],sum);
        expected[8*i+lane]=sum;
      }
      foreach(string mode in new[]{"u4","copy","u8"}){
        var f=lib.Bind(n,mode);
        Array.Fill(c,double.NaN);
        f(a,b,c);
        for(int j=0;j<c.Length;j++){
          if(BitConverter.DoubleToInt64Bits(c[j])!=BitConverter.DoubleToInt64Bits(expected[j]))
            throw new Exception("Output mismatch for "+mode+" at "+n+" / "+j);
          checkedValues++;
        }
        if(!a.AsSpan().SequenceEqual(savedA)||!b.AsSpan().SequenceEqual(savedB))
          throw new Exception("Modified an input");
        Reject(()=>f(null,b,c));
        Reject(()=>f(a,null,c));
        Reject(()=>f(a,b,null));
        Reject(()=>f(a,b,b));
        Reject(()=>f(new double[1],b,c));
        Reject(()=>f(a,new double[8*n+1],c));
        Reject(()=>f(a,b,new double[8*n-1]));
      }
    }
    return checkedValues;
  }
}
'@
Add-Type -TypeDefinition ($src+[Environment]::NewLine+$test) -CompilerOptions '/unsafe','/optimize+'
Write-Host ([Native8Tests]::Verify((Join-Path $PSScriptRoot 'blas-deps/native8/native8.dll'))) 'bitwise checks and 170 rejection tests passed.'
