$ErrorActionPreference='Stop'
$source=Join-Path ([IO.Path]::GetTempPath()) ("test-thin8-"+[guid]::NewGuid().ToString('N')+'.cs')
try {
  python (Join-Path $PSScriptRoot 'generate8.py') | Set-Content -LiteralPath $source -Encoding utf8NoBOM
  if($LASTEXITCODE -ne 0){throw 'Generation failed'}
  @'

public static class Verify8 {
  static void Invalid(Action f){
    try{f();}catch(ArgumentException){return;}
    throw new Exception("Invalid call accepted");
  }
  public static int Check(){
    int checks=0;
    var rng=new Random(4067);
    foreach(int n in new int[]{1,3,4,7,8,12,20,24,28,32,60,64,68,128,256,504,512,516,1000,1024,1536}){
      var a=new double[n*n];var b=new double[8*n];var c=new double[8*n];
      var expected=new double[8*n];
      for(int i=0;i<a.Length;i++)a[i]=rng.NextDouble()*2-1;
      for(int i=0;i<b.Length;i++)b[i]=rng.NextDouble()*2-1;
      for(int i=0;i<n;i++)for(int k=0;k<8;k++){
        double s=0;
        for(int j=0;j<n;j++)s=Math.FusedMultiplyAdd(a[i*n+j],b[8*j+k],s);
        expected[8*i+k]=s;
      }
      foreach(var f in new Action<int,double[],double[],double[]>[]{Tuned8.Multiply,SixRows.Multiply}){
        Array.Fill(c,double.NaN);
        f(n,a,b,c);
        for(int j=0;j<c.Length;j++){
          if(BitConverter.DoubleToInt64Bits(c[j])!=BitConverter.DoubleToInt64Bits(expected[j]))
            throw new Exception("Wrong output at n="+n);
          checks++;
        }
        Invalid(()=>f(n,a,b,b));
        Invalid(()=>f(n,a,b,null));
        Invalid(()=>f(n,new double[1+n*n],b,c));
        Invalid(()=>f(n,a,new double[8*n-1],c));
        Invalid(()=>f(n,a,b,new double[8*n-1]));
      }
    }
    return checks;
  }
}
'@ | Add-Content -LiteralPath $source -Encoding utf8NoBOM
  $files=foreach($name in 'Direct8.cs','SixRows.cs'){Join-Path $PSScriptRoot $name}
  Add-Type -Path ($files+@($source)) -CompilerOptions '/unsafe','/optimize+'
  Write-Host ([Verify8]::Check()) 'bitwise comparisons and 210 invalid calls passed.'
}finally{
  if(Test-Path -LiteralPath $source){Remove-Item -LiteralPath $source}
}
