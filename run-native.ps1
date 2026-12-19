param([string]$OutFile='native-local.json',[int]$StartSeed=41723)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused output filename.'}
$source=Join-Path ([IO.Path]::GetTempPath()) ("thin8-"+[guid]::NewGuid().ToString('N')+'.cs')
$generator=Join-Path $PSScriptRoot 'generate8.py'
try {
  python $generator | Set-Content -LiteralPath $source -Encoding utf8NoBOM
  $names=@('Direct8.cs','MklMatch.cs','NativeMatch.cs','Native8.cs')
  if($LASTEXITCODE -ne 0){throw 'Generation failed'}
  $files=foreach($name in $names){Join-Path $PSScriptRoot $name}
  Add-Type -Path ($files+@($source)) -CompilerOptions '/unsafe','/optimize+'
}finally{
  if(Test-Path -LiteralPath $source){Remove-Item -LiteralPath $source}
}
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
  foreach($n in $checks){[void]$bench.TestNative($n,$seed,$false,$true,$native)}
  foreach($rotate in $modes){
    foreach($n in $sizes){
      if($rotate -and $n -lt 256){continue}
      $row=$bench.TestNative($n,$seed,$rotate,$false,$native)
      Write-Host $n $seed $rotate (($row.med | ForEach-Object {$_.ToString('0.0000')}) -join ' ')
      $row
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  library=$bench.Info()
  methods=@('tuned','intelJit','u4','copy','u8','repeatU4')
  unit='ms per product'
  plans=(Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'plans8.json') | ConvertFrom-Json -AsHashtable)
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
