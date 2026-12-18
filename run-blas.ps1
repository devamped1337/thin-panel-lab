param([switch]$Layouts,[switch]$Conversions,[string]$OutFile='blas-local.json',[int]$StartSeed=54031,
      [string]$LibDir=(Join-Path $PSScriptRoot 'blas-deps'))
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused output filename.'}
if($Layouts -and $Conversions){throw 'Choose one trial mode.'}
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$src=foreach($name in 'Direct8.cs','BlasMatch.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$LibDir=(Resolve-Path -LiteralPath $LibDir).Path
$lp=Join-Path $LibDir 'scipy_openblas.dll'
$ilp=Join-Path $LibDir 'libscipy_openblas64_-13e2df515630b4a41f92893938845698.dll'
$bench=[BlasMatch]::new($lp,$ilp)
$bench.Info() | ForEach-Object {Write-Host $_.config 'Threads' $_.threads}
$checks=@(4,12,32,68,128,260)
$counts=if($Conversions){@(2,4,8)}else{@(1,2,8)}
$sizes=@(64,128,256,504,512,1000,1024,1536)
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes);[array]::Reverse($counts)}
  foreach($n in $checks){
    if($Layouts){[void]$bench.Layouts($n,$seed,$true); continue}
    foreach($k in $counts){[void]$bench.Measure($n,$k,$seed,$true,$Conversions.IsPresent)}
  }
  foreach($n in $sizes){
    if($Layouts){
      $row=$bench.Layouts($n,$seed,$false)
      Write-Host $n $seed (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
      $row
      continue
    }
    foreach($k in $counts){
      $row=$bench.Measure($n,$k,$seed,$false,$Conversions.IsPresent)
      Write-Host $n $seed $k (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
      $row
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  libraries=$bench.Info()
  methods=if($Layouts){@('direct8','ABC','At','Bt','AtBt','Ct','AtCt','BtCt','AtBtCt')}elseif($Conversions){@('direct8','copy32','copy64','wide32','wide64')}else{@('direct8','openblas32','openblas64','wide32','wide64')}
  unit='ms per batch'
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
