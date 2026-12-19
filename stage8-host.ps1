param([string]$Out='stage8-fp-local.json')
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Out){throw 'Use a fresh output path'}
$cpu = & (Join-Path $PSScriptRoot 'stage3-host.ps1') -Mode cpu | ConvertFrom-Json
$files = foreach($name in 'Direct8.cs','MklMatch.cs','Stage5.cs','Edge8.cs','Four7.cs','Stage8.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $files -CompilerOptions '/unsafe','/optimize+'
$dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
$env:MKL_NUM_THREADS='1'
$env:MKL_THREADING_LAYER='SEQUENTIAL'
$env:MKL_INTERFACE_LAYER='LP64'
$env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
$bench=[MklMatch]::new($dir)
$grid=@(@(4,4,4),@(5,5,4),@(4,4,8),@(6,6,6),@(8,8,4),@(8,8,8),@(8,8,12),@(12,12,7))
$sizes=foreach($g in $grid){2*$g[0]*$g[1]*$g[2]}
Push-Location -LiteralPath $PSScriptRoot
try{
  python -B -c "from stage3 import *; generate(DEPS/'stage8'/'base8','build',[$($sizes -join ',')],[8],json.loads((ROOT/'stage3-profile.json').read_text()))"
  if($LASTEXITCODE){throw 'Assembly build failed'}
}finally{Pop-Location}
$module=[Runtime.InteropServices.NativeLibrary]::Load((Join-Path $PSScriptRoot 'blas-deps/stage8/base8/panels.dll'))
try{
  $methods=@('direct','intelJit','stage7','stage8','build7','build8')
  $seed=163900
  $results=foreach($run in 0,1){
    for($j=0;$j -lt $grid.Length;$j++){
      $idx=if($run){$grid.Length-1-$j}else{$j}
      $a,$b,$c=$grid[$idx]
      Write-Host "Pass $run n=$($sizes[$idx])"
      for($i=0;$i -lt 2;$i++){
        $panel=@(2,8)[($i+$idx+$run)%2]
        $bench.Stage8($module,$a,$b,$c,$panel,($seed+100*$run+$idx*10+$panel))
      }
    }
  }
  [ordered]@{cpu=$cpu;library=$bench.Info();frequency=[Diagnostics.Stopwatch]::Frequency;
    methods=$methods;results=$results} |
    ConvertTo-Json -Compress -Depth 10 | Set-Content -LiteralPath $Out -Encoding utf8NoBOM
}finally{[Runtime.InteropServices.NativeLibrary]::Free($module)}
