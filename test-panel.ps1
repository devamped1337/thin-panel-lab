$ErrorActionPreference='Stop'
$src=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'NativePanel.cs')
$test=@'
public static class PanelTest {
  static int rejected;
  static void Reject(Action call){
    try{call();}catch(ArgumentException){rejected++;return;}
    throw new Exception("Bad call accepted");
  }
  public static string Run(string path,int[] sizes){
    var lib=new NativePanel(path);
    Reject(()=>lib.Bind(0,4));
    Reject(()=>lib.Bind(8193,16));
    Reject(()=>lib.Bind(64,12)); // not in the frozen grid
    Reject(()=>lib.Bind(sizes[0],8));
    long checkedValues=0;
    foreach(int n in sizes){
      // Two nonzero coefficients per row. Closed-form integer outputs also
      // check the row stride and both sides of a 32-column split.
      var a=new double[n*n];
      for(int i=0;i<n;i++){a[i*n+i]=2;a[i*n+(i+1)%n]=-3;}
      foreach(int w in new[]{4,12,16,32}){
        var b=new double[n*w];var c=new double[n*w];
        for(int i=0;i<b.Length;i++)b[i]=(i*71+19)%100003;
        Array.Fill(c,double.NaN);
        var f=lib.Bind(n,w);
        f(a,b,c);
        for(int i=0;i<c.Length;i++){
          if(c[i]!=2*b[i]-3*b[(i+w)%b.Length])throw new Exception("Wrong product");
          checkedValues++;
        }
        Reject(()=>f(null,b,c));
        Reject(()=>f(a,null,c));
        Reject(()=>f(a,b,null));
        Reject(()=>f(a,b,b));
        Reject(()=>f(a,b,a));
        Reject(()=>f(new double[1],b,c));
        Reject(()=>f(a,new double[b.Length+1],c));
        Reject(()=>f(a,b,new double[c.Length-1]));
      }
    }
    return $"{sizes.Length*4} bindings, {checkedValues} outputs and {rejected} rejected calls passed.";
  }
}
'@
Add-Type -TypeDefinition ($src+[Environment]::NewLine+$test) -CompilerOptions '/unsafe','/optimize+'
$grid=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'stage1-grid.json') | ConvertFrom-Json
[PanelTest]::Run((Join-Path $PSScriptRoot 'blas-deps/stage2/stage2.dll'),[int[]]$grid.sizes)
