param([ValidateSet('cpu','train','test','repeat')][string]$Mode='cpu',[string]$Dll,[string]$Out)
$ErrorActionPreference='Stop'
if(-not $IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64' -or
   -not [System.Runtime.Intrinsics.X86.Avx2]::IsSupported -or -not [System.Runtime.Intrinsics.X86.Fma]::IsSupported){
  throw 'Windows x64 with AVX2 and FMA is required'
}
$cpu=[ordered]@{
  model=[Microsoft.Win32.Registry]::GetValue('HKEY_LOCAL_MACHINE\HARDWARE\DESCRIPTION\System\CentralProcessor\0','ProcessorNameString','unknown').Trim()
  signature=[System.Runtime.Intrinsics.X86.X86Base]::CpuId(1,0).Item1
  arch='win-x64-avx2-fma'
  runtime=[Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
}
if($Mode -eq 'cpu'){$cpu | ConvertTo-Json -Compress;return}
if(Test-Path -LiteralPath $Out){throw 'Output exists'}
$files=foreach($name in 'Direct8.cs','MklMatch.cs','Stage1.cs','Stage4.cs'){Join-Path $PSScriptRoot $name}
Add-Type -Path $files -CompilerOptions '/unsafe','/optimize+'
$bench=$null
$lib=$null
if($Mode -ne 'train'){
  $dir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'blas-deps/mkl')).Path
  $env:MKL_NUM_THREADS='1'
  $env:MKL_THREADING_LAYER='SEQUENTIAL'
  $env:MKL_INTERFACE_LAYER='LP64'
  $env:PATH=$dir+[IO.Path]::PathSeparator+$env:PATH
  $bench=[MklMatch]::new($dir)
  $lib=$bench.Info()
}
$grid=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'stage3-grid.json') | ConvertFrom-Json
$module=[Runtime.InteropServices.NativeLibrary]::Load([IO.Path]::GetFullPath($Dll))
try{
  $repeat=($Mode -eq 'repeat')
  $sizes=if($repeat){$grid.test}else{$grid.$Mode}
  if($repeat){[array]::Reverse($sizes)}
  $rows=for($i=0;$i -lt $sizes.Count;$i++){
    $n=$sizes[($i*5)%$sizes.Count]
    Write-Host "$Mode $($i+1)/$($sizes.Count)  n=$n"
    for($j=0;$j -lt 5;$j++){
      $w=@(4,8,12,16,32)[($i+$j)%5]
      foreach($t in 0,1){
        [MklMatch]::Stage4($bench,$module,$w,$n,(($i+$j+$t+[int]$repeat)%2 -ne 0),$repeat)
      }
    }
  }
  [ordered]@{cpu=$cpu;mode=$Mode;library=$lib;frequency=[Diagnostics.Stopwatch]::Frequency;results=$rows} |
    ConvertTo-Json -Compress -Depth 10 | Set-Content -LiteralPath $Out -Encoding utf8NoBOM
}finally{[Runtime.InteropServices.NativeLibrary]::Free($module)}
