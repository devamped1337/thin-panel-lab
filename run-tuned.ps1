param([switch]$Train,[switch]$Stride,[string]$OutFile='tuned-local.json',[int]$StartSeed=11351)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused output filename.'}
if($Train -and $Stride){throw 'Choose either training or stride validation.'}
$source=Join-Path ([IO.Path]::GetTempPath()) ("thin8-"+[guid]::NewGuid().ToString('N')+'.cs')
$generator=Join-Path $PSScriptRoot 'generate8.py'
try {
  if($Train){
    python $generator --training | Set-Content -LiteralPath $source -Encoding utf8NoBOM
    $names=@('Direct8.cs','Tune8.cs')
  }else{
    python $generator --control | Set-Content -LiteralPath $source -Encoding utf8NoBOM
    $names=@('Direct8.cs','MklMatch.cs','TunedMatch.cs','SixRows.cs')
  }
  if($LASTEXITCODE -ne 0){throw 'Generation failed'}
  $files=foreach($name in $names){Join-Path $PSScriptRoot $name}
  Add-Type -Path ($files+@($source)) -CompilerOptions '/unsafe','/optimize+'
}finally{
  if(Test-Path -LiteralPath $source){Remove-Item -LiteralPath $source}
}
$sizes=@(64,128,256,504,512,1000,1024,1536)
if($Train){
  $rows=foreach($seed in 1327,1428,1529,1630){
    foreach($n in $sizes){
      $row=[Tune8]::Run($n,$seed)
      Write-Host 'Trained' $n $seed
      $row
    }
    [array]::Reverse($sizes)
  }
  [ordered]@{methods=[Tuned8]::Names;results=$rows;unit='ms per product'} |
    ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
  return
}
$dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
$env:MKL_NUM_THREADS='1'
$env:MKL_THREADING_LAYER='SEQUENTIAL'
$env:MKL_INTERFACE_LAYER='LP64'
$env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
$bench=[MklMatch]::new($dir)
Write-Host ($bench.Info() | ConvertTo-Json -Compress)
$checks=@(4,12,68,128,260,512,1000,1024,1536,504,256,64)
$modes=@($false,$true)
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes);[array]::Reverse($modes)}
  foreach($n in $checks){[void]$bench.TestPlans($n,$seed,$false,$true,$Stride.IsPresent)}
  foreach($rotate in $modes){
    foreach($n in $sizes){
      if($rotate -and $n -lt 256){continue}
      $row=$bench.TestPlans($n,$seed,$rotate,$false,$Stride.IsPresent)
      Write-Host $n $seed $rotate (($row.med | ForEach-Object {$_.ToString('0.0000')}) -join ' ')
      $row
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  library=$bench.Info()
  methods=if($Stride){@('direct8','sixRows','intelJit','uniform','tuned')}else{@('direct8','dgemm','intelJit','uniform','tuned')}
  unit='ms per product'
  plans=(Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'plans8.json') | ConvertFrom-Json -AsHashtable)
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
