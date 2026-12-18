param([string]$OutFile='pairs-local.json',[int]$StartSeed=59031)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused output filename.'}
$files=foreach($name in 'Direct8.cs','MklMatch.cs','Native8.cs','NativePairs.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $files -CompilerOptions '/unsafe','/optimize+'
$sizes=@(64,128,256,504,512,1000,1024,1536)
$dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
$env:MKL_NUM_THREADS='1'
$env:MKL_THREADING_LAYER='SEQUENTIAL'
$env:MKL_INTERFACE_LAYER='LP64'
$env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
$bench=[MklMatch]::new($dir)
$native=[Native8]::new((Join-Path $PSScriptRoot 'blas-deps/native8/native8.dll'))
Write-Host ($bench.Info() | ConvertTo-Json -Compress)
$checks=$sizes.Clone()
$modes=@($false,$true)
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes);[array]::Reverse($modes)}
  foreach($rotate in $modes){
    foreach($n in $sizes){
      if($rotate -and $n -lt 256){continue}
      Write-Host $n $seed $rotate
      $bench.NativePairs($n,$seed,$rotate,$native)
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  library=$bench.Info()
  methods=@('u4','intelJit')
  unit='ms per product'
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
