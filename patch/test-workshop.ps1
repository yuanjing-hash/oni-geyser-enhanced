param(
    [Parameter(Mandatory = $true)][string]$GameManaged,
    [Parameter(Mandatory = $true)][string]$DefaultConfig,
    [string]$CanonicalConfig = (Join-Path $PSScriptRoot '..\config\CustomizeGeyser.json')
)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$testDir = Join-Path $PSScriptRoot ('test-results\workshop-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testDir | Out-Null
$json = Join-Path $testDir 'Newtonsoft.Json.dll'
Copy-Item -LiteralPath (Join-Path $GameManaged 'Newtonsoft.Json.dll') -Destination $json
$runner = Join-Path $testDir 'WorkshopBootstrapTests.exe'
& $compiler /nologo /target:exe "/out:$runner" "/reference:$json" (Join-Path $PSScriptRoot 'WorkshopBootstrap.cs') (Join-Path $PSScriptRoot 'WorkshopEntry.cs') (Join-Path $PSScriptRoot 'tests\WorkshopGameFixture.cs') (Join-Path $PSScriptRoot 'tests\WorkshopBootstrapTests.cs')
if ($LASTEXITCODE -ne 0) { throw 'Workshop regression fixture compilation failed.' }
$results = & $runner ([IO.Path]::GetFullPath($DefaultConfig)) ([IO.Path]::GetFullPath($CanonicalConfig)) (Join-Path $testDir 'fixtures')
if ($LASTEXITCODE -ne 0) { throw 'Workshop bootstrap regression failed.' }
$results | Set-Content -LiteralPath (Join-Path $testDir 'results.txt') -Encoding UTF8
$results
Write-Output "Isolated evidence: $testDir"
