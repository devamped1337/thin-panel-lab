# PowerShell 7.4+ on x64 with AVX2 and FMA. Run from a fresh process.
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'PanelAVX.cs') -CompilerOptions '/unsafe','/optimize+'
$results = foreach ($n in 64,128,256,512,1024) {
    foreach ($seed in 31415,57641) {
        $row = [PanelAVX]::Measure($n, $seed)
        Write-Host $n $seed ($row.med -join ' ')
        $row
    }
}
$report = [ordered]@{
    runtime = [System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
    architecture = [System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString()
    powershell = $PSVersionTable.PSVersion.ToString()
    methods = @('direct','setup','apply','setup+apply')
    unit = 'ms'
    results = $results
}
$report | ConvertTo-Json -Depth 9 | Set-Content -Encoding utf8NoBOM -LiteralPath (Join-Path $PSScriptRoot 'avx-results.json')
