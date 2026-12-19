param([string]$OutFile='shared-local.json',[int]$StartSeed=62731)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused -OutFile path.'}
$src=foreach($name in 'LayoutStudy.cs','Tiles.cs','Registers.cs','Shared.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$sizes=@(128,256,504,512,1000,1024)
$methods=@('direct4','packed2','packedRows2','packed3','ordinary2','ordinary3','total2','total3')
$scale=foreach($seed in $StartSeed,($StartSeed+101)){
  foreach($n in 4,12,68,128,516){
    foreach($exp in -44,-32,0,32,44){[LayoutStudy]::TestScale($n,$seed,$exp)}
  }
}
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  if($seed -ne $StartSeed){[array]::Reverse($sizes)}
  foreach($n in $sizes){
    $row=[LayoutStudy]::TotalTest($n,$seed)
    Write-Host $n $seed (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
    $row
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  methods=$methods
  unit='ms'
  scale=$scale
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
