param([string]$OutFile='registers-local.json',[int]$StartSeed=41021)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused -OutFile path.'}
$src=foreach($name in 'LayoutStudy.cs','Tiles.cs','Registers.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $src -CompilerOptions '/unsafe','/optimize+'
$sizes=@(128,256,504,512,1000,1024)
$checks=@(4,8,12,16,20,28,36,60,68,132,516,1028)
$methods=@('direct4','direct6','packed2','packedRows2','t16','rows2t16','rows2t32','rows2t64')
$rows=foreach($seed in $StartSeed,($StartSeed+101)){
  foreach($n in $checks){[void][LayoutStudy]::RegisterTest($n,$seed,$true)}
  if($seed -ne $StartSeed){[array]::Reverse($sizes)}
  foreach($n in $sizes){
    $row=[LayoutStudy]::RegisterTest($n,$seed,$false)
    Write-Host $n $seed (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
    $row
  }
}
[ordered]@{
  runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
  powershell=$PSVersionTable.PSVersion.ToString()
  methods=$methods
  unit='ms'
  checks=$checks
  results=$rows
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
