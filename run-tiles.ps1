param([string]$OutFile='tiles-local.json')
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutFile){throw 'Choose an unused -OutFile path.'}
Add-Type -Path @((Join-Path $PSScriptRoot 'LayoutStudy.cs'),(Join-Path $PSScriptRoot 'Tiles.cs')) -CompilerOptions '/unsafe','/optimize+'
$rows = foreach ($seed in 31415,57642) {
    $sizes = @(128,256,504,512,1000,1024)
    if ($seed -eq 57642) {[array]::Reverse($sizes)}
    foreach ($n in $sizes) {
        $row = [LayoutStudy]::MeasureTiles($n,$seed)
        Write-Host $n $seed (($row.med | ForEach-Object { $_.ToString('0.0000') }) -join ' ')
        $row
    }
}
$sweeps = foreach ($seed in 31415,57642) {
    $sweep = [LayoutStudy]::ProbePitch($seed)
    Write-Host 'row' $seed ($sweep.rowMed -join ' ')
    Write-Host 'tile' $seed ($sweep.tileMed -join ' ')
    $sweep
}
$reuse = foreach ($seed in 31415,57642) {
    foreach ($n in 512,1024) {
        foreach ($k in 1,8,32) {
            $row = [LayoutStudy]::MeasureReuse($n,$seed,$k)
            Write-Host 'Reuse' $n $seed $k ($row.med -join ' ')
            $row
        }
    }
}
[ordered]@{
    reuse=$reuse
    batchMethods=@('direct4','pack2+packed2','sums+t16','fused+t16')
    runtime=[System.Runtime.InteropServices.RuntimeInformation]::FrameworkDescription
    powershell=$PSVersionTable.PSVersion.ToString()
    methods=@('direct4','direct128','pair','packed2','row','t8','t16','t32','t64','sums','pack2','sums+t32')
    unit='ms'
    results=$rows
    sweeps=$sweeps
} | ConvertTo-Json -Depth 9 -Compress | Set-Content -LiteralPath $OutFile -Encoding utf8NoBOM
