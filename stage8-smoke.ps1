# Standalone regression test for both FP64 paths. No BLAS or assembler needed.
$ErrorActionPreference='Stop'
$test=@'
public static class Smoke8 {
  public static int Run(){
    var rng=new Random(72816);
    int cases=0;
    for(int n=6;n<=128;n++){
      var plan=new Edge8(n);
      double[] A=new double[n*n];
      for(int pass=0;pass<2;pass++){
        for(int j=0;j<A.Length;j++)A[j]=rng.Next(-5,6);
        plan.Make(A);
        foreach(int width in new[]{2,8}){
          double[] B=new double[n*width],C=new double[B.Length],refC=new double[B.Length];
          for(int t=0;t<2;t++){
            for(int j=0;j<B.Length;j++)B[j]=rng.Next(-5,6);
            for(int i=0;i<n;i++)for(int j=0;j<width;j++){
              double z=0;
              for(int k=0;k<n;k++)z+=A[i*n+k]*B[k*width+j];
              refC[i*width+j]=z;
            }
            {
              Array.Fill(C,double.NaN);
              if(width==2){
                plan.Apply2(B,C);
              }else{
                plan.Apply8(B,C);
              }
              if(!refC.AsSpan().SequenceEqual(C))
                throw new Exception($"Failed n={n}, width={width}");
              cases++;
            }
          }
        }
      }
    }
    return cases;
  }
}
'@
$src=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'Edge8.cs')
Add-Type -TypeDefinition ($src+[Environment]::NewLine+$test) -CompilerOptions '/unsafe','/optimize+'
Write-Host "$([Smoke8]::Run()) exact comparisons passed"
