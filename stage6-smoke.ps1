# Standalone regression test for both FP64 paths. No BLAS or assembler needed.
$ErrorActionPreference='Stop'
$test=@'
public static class Smoke6 {
  public static int Run(){
    var rng=new Random(60213);
    int cases=0;
    for(int c=1;c<=13;c++)foreach(var ab in new[]{(1,1),(2,1),(1,3),(2,3)}){
      int n=2*ab.Item1*ab.Item2*c;
      var plan=new Four6(ab.Item1,ab.Item2,c);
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
            foreach(bool strip in new[]{true,false}){
              Array.Fill(C,double.NaN);
              if(width==2){
                if(strip)plan.ApplyStrip2(B,C);else plan.Apply2(B,C);
              }else{
                if(strip)plan.ApplyStrip8(B,C);else plan.Apply8(B,C);
              }
              if(!refC.AsSpan().SequenceEqual(C))
                throw new Exception($"Failed {ab}, c={c}, width={width}, strip={strip}");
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
$src=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'Four6.cs')
Add-Type -TypeDefinition ($src+[Environment]::NewLine+$test) -CompilerOptions '/unsafe','/optimize+'
Write-Host "$([Smoke6]::Run()) exact comparisons passed"
