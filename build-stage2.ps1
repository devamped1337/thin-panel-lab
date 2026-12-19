$ErrorActionPreference='Stop'
$deps=Join-Path $PSScriptRoot 'blas-deps'
$zig=Join-Path $deps 'zig14/zig.exe'
if(!(Test-Path -LiteralPath $zig)){throw 'Run python fetch-zig.py first.'}
$build=Join-Path $deps 'stage2'
[void][IO.Directory]::CreateDirectory($build)
$env:ZIG_GLOBAL_CACHE_DIR=Join-Path $build 'cache'
$env:ZIG_LOCAL_CACHE_DIR=Join-Path $build 'local'
Push-Location $build
try{
  python -B (Join-Path $PSScriptRoot 'stage2.py') > stage2.s
  if($LASTEXITCODE -ne 0){throw 'Source generation failed'}
  & $zig -cc1as -triple x86_64-pc-windows-msvc -filetype obj -o stage2.obj stage2.s
  if($LASTEXITCODE -ne 0){throw 'Assembly failed'}
  & $zig lld-link /dll /noentry /nodefaultlib /machine:x64 /out:stage2.dll stage2.obj
  if($LASTEXITCODE -ne 0){throw 'Link failed'}
  Get-FileHash -LiteralPath stage2.dll
}finally{Pop-Location}
