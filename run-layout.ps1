param([string]$OutFile = 'layout-local.json')
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $OutFile) {throw "Output already exists. Choose another -OutFile."}
Add-Type -Path (Join-Path $PSScriptRoot 'LayoutStudy.cs') -CompilerOptions '/unsafe','/optimize+'
$rows = foreach ($seed in 31415,57641) {
    $sizes = @(64,128,256,504,512,1000,1024)
    if ($seed -eq 57641) {[array]::Reverse($sizes)}
    foreach ($n in $sizes) {
        $row = [LayoutStudy]::Measure($n, $seed)
        Write-Host $n $seed (($row.med | ForEach-Object { $_.ToString('0.00000') }) -join ' ')
        $row
    }
}
$controls = foreach ($n in 512,1000,1024) {
    foreach ($seed in 31415,57641) {
        $row = [LayoutStudy]::Stride($n, $seed)
        Write-Host 'Stride' $n $seed ($row.med -join ' ')
        $row
    }
}
[ordered]@{
    controls = $controls
    runtime = [System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
    architecture = [System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString()
    powershell = $PSVersionTable.PSVersion.ToString()
    methods = @('direct','direct4','pair','packed2','packed3','setup','setup2','setup3')
    unit = 'ms'
    results = $rows
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
