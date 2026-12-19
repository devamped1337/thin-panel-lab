param([ValidateSet(4,12,16,32)][int]$Width=4,[ValidateRange(1,2)][int]$Pass=1,[string]$Prefix='stage2-local')
$ErrorActionPreference='Stop'
$cpu=[Microsoft.Win32.Registry]::GetValue('HKEY_LOCAL_MACHINE\HARDWARE\DESCRIPTION\System\CentralProcessor\0','ProcessorNameString','unknown').Trim()
Write-Host $cpu
foreach($half in 1,2){
  if(Test-Path -LiteralPath "$Prefix-$Width-$Pass-$half.json"){throw 'Choose a new prefix'}
}
$files=foreach($name in 'Direct8.cs','MklMatch.cs','Stage1.cs','Stage2.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $files -CompilerOptions '/unsafe','/optimize+'
$dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
$env:MKL_NUM_THREADS='1'
$env:MKL_THREADING_LAYER='SEQUENTIAL'
$env:MKL_INTERFACE_LAYER='LP64'
$env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
$bench=[MklMatch]::new($dir)
$dll=Join-Path $PSScriptRoot 'blas-deps/stage2/stage2.dll'
$module=[Runtime.InteropServices.NativeLibrary]::Load($dll)
$grid=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'stage1-grid.json') -Raw | ConvertFrom-Json
try {
  $all=@($grid.sizes)+@($grid.rotating)
  if($Pass -eq 2){[array]::Reverse($all)}
  foreach($half in 1,2){
    $rows=for($i=118*($half-1);$i -lt 118*$half;$i++){
      $index=if($Pass -eq 1){$i}else{235-$i}
      $n=[int]$all[$i]
      $skew=(($index+$Pass-1)%2 -eq 1)
      if($i%20 -eq 0){Write-Host "Width $Width, pass $Pass, case $i, n=$n"}
      $bench.Stage2($module,$Width,$n,$skew,($index -ge 200))
    }
    [ordered]@{
      width=$Width
      pass=$Pass
      half=$half
      runtime=[Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
      powershell=$PSVersionTable.PSVersion.ToString()
      cpu=$cpu
      library=$bench.Info()
      frequency=[Diagnostics.Stopwatch]::Frequency
      dllSha256=(Get-FileHash -LiteralPath $dll).Hash
      results=$rows
    } | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath "$Prefix-$Width-$Pass-$half.json" -Encoding utf8NoBOM
  }
}finally{[Runtime.InteropServices.NativeLibrary]::Free($module)}
