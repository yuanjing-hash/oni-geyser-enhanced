param(
    [Parameter(Mandatory = $true)][string]$GameManaged,
    [string]$HelperPath = (Join-Path $PSScriptRoot 'CustomizeGeyserPortable.dll'),
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'test-results\compatibility')
)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$testDir = $OutputDirectory
New-Item -ItemType Directory -Path $testDir -Force | Out-Null
$unity = Join-Path $testDir 'UnityEngine.CoreModule.dll'
$helper = Join-Path $testDir 'CustomizeGeyserPortable.dll'
$harmony = Join-Path $testDir '0Harmony.dll'
Copy-Item -LiteralPath $HelperPath -Destination $helper -Force
Copy-Item -LiteralPath (Join-Path $GameManaged '0Harmony.dll') -Destination $harmony -Force
& $compiler /nologo /target:library "/out:$unity" (Join-Path $PSScriptRoot 'tests\UnityEngineFixture.cs')
if ($LASTEXITCODE -ne 0) { throw 'Unity lifetime fixture compilation failed.' }
$fixture = Join-Path $testDir 'FixtureModManager.dll'
$badFixture = Join-Path $testDir 'UnsupportedModManager.dll'
$badRootFixture = Join-Path $testDir 'UnsupportedRootModManager.dll'
& $compiler /nologo /target:library /optimize- "/out:$fixture" "/reference:$unity" (Join-Path $PSScriptRoot 'tests\ModManagerFixture.cs')
if ($LASTEXITCODE -ne 0) { throw 'Supported target fixture compilation failed.' }
& $compiler /nologo /target:library /optimize- /define:BAD_SIGNATURE "/out:$badFixture" "/reference:$unity" (Join-Path $PSScriptRoot 'tests\ModManagerFixture.cs')
if ($LASTEXITCODE -ne 0) { throw 'Unsupported target fixture compilation failed.' }
& $compiler /nologo /target:library /optimize- /define:MISSING_ROOT_FIELD "/out:$badRootFixture" "/reference:$unity" (Join-Path $PSScriptRoot 'tests\ModManagerFixture.cs')
if ($LASTEXITCODE -ne 0) { throw 'Unsupported root fixture compilation failed.' }
$runner = Join-Path $testDir 'CompatibilityTests.exe'
& $compiler /nologo /target:exe "/out:$runner" "/reference:$unity" "/reference:$helper" "/reference:$harmony" (Join-Path $PSScriptRoot 'tests\CompatibilityTests.cs')
if ($LASTEXITCODE -ne 0) { throw 'Compatibility regression compilation failed.' }
$results = @()
foreach ($case in @(@('absent', ''), @('supported', $fixture), @('unsupported', $badFixture), @('unsupported', $badRootFixture))) {
    $results += & $runner $case[0] $case[1]
    if ($LASTEXITCODE -ne 0) { throw "Compatibility regression failed: $($case[0])" }
}
$results | Set-Content -LiteralPath (Join-Path $testDir 'results.txt') -Encoding utf8
$results
