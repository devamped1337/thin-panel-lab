param([string]$OutFile='split-local.json',[int]$StartSeed=86427)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused -OutFile path.'}
$src=foreach($name in 'LayoutStudy.cs','Tiles.cs','Registers.cs','Direct8.cs','Split.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$sizes=@(128,256,512,1008,1024)
$counts=@(1,2,8)
$checks=@(16,32,48,80,144,272)
$methods=@('direct4','direct6','unroll2','eight','seven','setup+seven','joint','across')
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes);[array]::Reverse($counts)}
  foreach($n in $checks){
    foreach($k in $counts){[void][LayoutStudy]::SplitTest($n,$seed,$k,$true)}
  }
  foreach($n in $sizes){
    foreach($k in $counts){
      $row=[LayoutStudy]::SplitTest($n,$seed,$k,$false)
      Write-Host $n $seed $k (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
      $row
    }
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  api='ThinDirect8.Multiply'
  methods=$methods
  unit='ms per batch'
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
