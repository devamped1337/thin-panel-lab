$ErrorActionPreference='Stop'
$src=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'FloatPanel.cs')
$test=@'
public static class FloatPanelTest {
  static int rejected;
  static void Reject(Action call){
    try{call();}catch(ArgumentException){rejected++;return;}
    throw new Exception("Invalid call accepted");
  }
  public static string Run(string path,int[] sizes){
    var lib=new FloatPanel(path);
    Reject(()=>lib.Bind(11,4));
    Reject(()=>lib.Bind(8193,16));
    Reject(()=>lib.Bind(555,12));
    Reject(()=>lib.Bind(sizes[0],5));
    long checkedValues=0;
    foreach(int n in sizes){
      var a=new float[n*n];
      // Include exact terms on opposite sides of chunk boundaries.
      int[] indices={255%n,256%n,0,n/2,n-1,31%n,32%n,63%n,64%n,127%n,128%n};
      for(int i=0;i<n;i++)for(int j=0;j<indices.Length;j++)
        a[i*n+(indices[j]+i)%n]+=j-3;
      foreach(int w in new[]{4,8,12,16,32}){
        var b=new float[n*w];var c=new float[n*w];
        for(int i=0;i<b.Length;i++)b[i]=(i*71+19)%10007;
        Array.Fill(c,float.NaN);
        var f=lib.Bind(n,w);
        f(a,b,c);
        for(int i=0;i<c.Length;i++){
          float expected=0;
          for(int j=0;j<indices.Length;j++)expected+=(j-3)*b[(i+indices[j]*w)%b.Length];
          if(c[i]!=expected)throw new Exception($"Bad value n={n} w={w} i={i}");
          checkedValues++;
        }
        Reject(()=>f(null,b,c));
        Reject(()=>f(a,null,c));
        Reject(()=>f(a,b,null));
        Reject(()=>f(a,b,b));
        Reject(()=>f(a,b,a));
        Reject(()=>f(new float[1],b,c));
        Reject(()=>f(a,new float[b.Length+1],c));
        Reject(()=>f(a,b,new float[c.Length-1]));
      }
    }
    return $"{sizes.Length*5} bindings, {checkedValues} exact outputs, {rejected} rejections passed.";
  }
}
'@
Add-Type -TypeDefinition ($src+[Environment]::NewLine+$test) -CompilerOptions '/unsafe','/optimize+'
$sizes=[int[]]@(12,63,64,65,66,67,128,255,256,257,258,259,767,768,769,770,771,1535,1536)
$dir=Join-Path $PSScriptRoot ('blas-deps/stage4/check-'+[guid]::NewGuid().ToString('N'))
python -B (Join-Path $PSScriptRoot 'stage4.py') build --sizes @sizes --out $dir
if($LASTEXITCODE){throw 'Build failed'}
[FloatPanelTest]::Run($dir,$sizes)
# A foreign profile must be rejected even before locating the native DLL.
$other=Join-Path $dir 'mismatched'
[void][IO.Directory]::CreateDirectory($other)
$manifest=Get-Content -Raw -LiteralPath (Join-Path $dir 'manifest.json') | ConvertFrom-Json
$manifest.cpu.model='Deliberately mismatched processor'
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $other 'manifest.json') -Encoding utf8NoBOM
try{[void][FloatPanel]::new($other);throw 'Mismatched CPU accepted'}
catch [PlatformNotSupportedException]{Write-Host 'Mismatched CPU rejected'}
Write-Host "Test build retained in $dir"
