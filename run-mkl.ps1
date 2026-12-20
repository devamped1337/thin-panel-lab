param([switch]$Lifetime,[string]$OutFile='mkl-local.json',[int]$StartSeed=54031)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused output filename.'}
$dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
$env:MKL_NUM_THREADS='1'
$env:MKL_THREADING_LAYER='SEQUENTIAL'
$env:MKL_INTERFACE_LAYER='LP64'
$env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
$src=foreach($name in 'Direct8.cs','MklMatch.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$bench=[MklMatch]::new($dir)
Write-Host ($bench.Info() | ConvertTo-Json -Compress)
$sizes=@(64,128,256,504,512,1000,1024,1536)
$checks=@(4,12,32,68,128,260)
$modes=@($false,$true)
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes);[array]::Reverse($modes)}
  foreach($n in $checks){[void]$bench.Measure($n,$seed,$false,$true)}
  if($Lifetime){
    foreach($n in $sizes){
      $batches=if($n -le 128){@(1,8,32,128)}elseif($n -le 512){@(1,8,32)}else{@(1,2,8)}
      if($seed -ne $StartSeed){[array]::Reverse($batches)}
      foreach($k in $batches){
        $row=$bench.Lifetime($n,$seed,$k)
        Write-Host $n $seed $k (($row.med | ForEach-Object {$_.ToString('0.0000')}) -join ' ')
        $row
      }
    }
    continue
  }
  foreach($rotate in $modes){
    foreach($n in $sizes){
      if($rotate -and $n -lt 256){continue}
      $row=$bench.Measure($n,$seed,$rotate,$false)
      Write-Host $n $seed $rotate $row.status (($row.med | ForEach-Object {$_.ToString('0.0000')}) -join ' ')
      $row
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  library=$bench.Info()
  methods=@('direct8','dgemm','created')
  unit=if($Lifetime){'ms per batch'}else{'ms per product'}
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
