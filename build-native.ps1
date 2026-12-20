$ErrorActionPreference='Stop'
$deps=Join-Path $PSScriptRoot 'blas-deps'
$zig=Join-Path $deps 'zig14/zig.exe'
if(!(Test-Path -LiteralPath $zig)){throw 'Run python fetch-zig.py first.'}
$build=Join-Path $deps 'native8'
[void][IO.Directory]::CreateDirectory($build)
$env:ZIG_GLOBAL_CACHE_DIR=Join-Path $build 'cache'
$env:ZIG_LOCAL_CACHE_DIR=Join-Path $build 'local'
Push-Location $build
try{
  python -B (Join-Path $PSScriptRoot 'native8.py') | Set-Content -LiteralPath native8.s -Encoding ascii
  if($LASTEXITCODE -ne 0){throw 'Source generation failed'}
  & $zig -cc1as -triple x86_64-pc-windows-msvc -filetype obj -o native8.obj native8.s
  if($LASTEXITCODE -ne 0){throw 'Assembly failed'}
  & $zig lld-link /dll /noentry /nodefaultlib /machine:x64 /out:native8.dll native8.obj
  if($LASTEXITCODE -ne 0){throw 'Link failed'}
  Get-FileHash -LiteralPath native8.dll
}finally{Pop-Location}
