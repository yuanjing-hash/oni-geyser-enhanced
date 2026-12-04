param([Parameter(Mandatory = $true)][string]$GameManaged)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$testDir = Join-Path $PSScriptRoot ('test-results\geyser-dormancy-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testDir | Out-Null
$harmony = Join-Path $testDir '0Harmony.dll'
Copy-Item -LiteralPath (Join-Path $GameManaged '0Harmony.dll') -Destination $harmony
$runner = Join-Path $testDir 'GeyserDormancyTests.exe'
& $compiler /nologo /target:exe /optimize- "/out:$runner" "/reference:$harmony" `
    (Join-Path $PSScriptRoot 'GeyserDormancySchedule.cs') (Join-Path $PSScriptRoot 'tests\GeyserDormancyTests.cs')
if ($LASTEXITCODE -ne 0) { throw 'Geyser dormancy fixture compilation failed.' }
$result = & $runner
if ($LASTEXITCODE -ne 0) { throw 'Geyser dormancy Harmony fixture failed.' }
$result | Set-Content -LiteralPath (Join-Path $testDir 'results.txt') -Encoding UTF8
$result
