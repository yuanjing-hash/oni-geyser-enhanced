param()
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$scratch = Join-Path $repo ('build\tests\installer-upgrade-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch -Force | Out-Null

# Every installation target is an isolated fixture, so a real user's running
# game must not affect this test. The product process check remains unchanged.
function Get-Process { param([string[]]$Name, $ErrorAction) }
function Assert-True($value, [string]$message) {
    if (!$value) { throw $message }
}
function New-Mod([int]$platform, [string]$id, [bool]$enabled, [string[]]$dlcs) {
    [pscustomobject]@{
        label = [pscustomobject]@{ distribution_platform = $platform; id = $id; title = $id; version = 0 }
        status = 1; enabled = $enabled; enabledForDlc = @($dlcs); crash_count = 0
        reinstall_path = $null; staticID = $id
    }
}

$bundle = Join-Path $scratch 'bundle'
$mod = Join-Path $bundle 'payload\local\CustomizeGeyserComplete'
New-Item -ItemType Directory -Path $mod -Force | Out-Null
foreach ($file in @('Install.ps1', 'Restore.ps1')) {
    Copy-Item -LiteralPath (Join-Path $repo ('package\' + $file)) -Destination (Join-Path $bundle $file)
}
Copy-Item -LiteralPath (Join-Path $repo 'config\CustomizeGeyser.json') -Destination (Join-Path $bundle 'payload\CustomizeGeyser.json')
foreach ($file in @('CustomizeGeyser.dll', 'CustomizeGeyserPortable.dll', 'mod.yaml', 'mod_info.yaml')) {
    [IO.File]::WriteAllText((Join-Path $mod $file), 'Isolated installer fixture; not a playable mod.')
}
$expectedTitle = (Get-Content -LiteralPath (Join-Path $repo 'config\release.json') -Raw -Encoding UTF8 | ConvertFrom-Json).title

foreach ($mode in @('base', 'dlc')) {
    $oni = Join-Path $scratch $mode
    $local = Join-Path $oni 'mods\local\CustomizeGeyserComplete'
    $saves = Join-Path $oni 'save_files'
    New-Item -ItemType Directory -Path $local, $saves -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $local 'previous.txt'), 'previous local version')
    [IO.File]::WriteAllText((Join-Path $saves 'colony.sav'), 'original save fixture')
    $base = $mode -eq 'base'
    $dlcs = @()
    if (!$base) { $dlcs = @('EXPANSION1_ID') }
    $entries = @(
        (New-Mod 1 '1861107947' $false @()),
        (New-Mod 1 '3829424242' $false @()),
        (New-Mod 0 'CustomizeGeyserComplete' $base $dlcs),
        (New-Mod 1 'unrelated-mod' $true @())
    )
    $modsPath = Join-Path $oni 'mods\mods.json'
    [pscustomobject]@{ version = 1; mods = $entries; mod_load_in_progress = $false } |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $modsPath -Encoding UTF8
    $originalSettings = [IO.File]::ReadAllBytes($modsPath)

    & (Join-Path $bundle 'Install.ps1') -OniRoot $oni
    $installed = Get-Content -LiteralPath $modsPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $entry = @($installed.mods | Where-Object { $_.label.distribution_platform -eq 0 -and $_.label.id -eq 'CustomizeGeyserComplete' })
    Assert-True ($entry.Count -eq 1) 'Upgrade duplicated the local entry.'
    Assert-True ($entry[0].enabled -eq $base) 'Upgrade changed base-game activation.'
    Assert-True ((@($entry[0].enabledForDlc) -join ',') -eq ($dlcs -join ',')) 'Upgrade changed DLC activation.'
    Assert-True ($entry[0].label.title -eq $expectedTitle) 'Installer title differs from release metadata.'
    Assert-True ($entry[0].staticID -eq 'CustomizeGeyser') 'Save-facing static ID changed.'
    Assert-True (@($installed.mods | Where-Object { $_.label.id -in @('1861107947', '3829424242') -and ($_.enabled -or @($_.enabledForDlc).Count) }).Count -eq 0) 'Original Steam mods became enabled.'
    Assert-True (@($installed.mods | Where-Object { $_.label.id -eq 'unrelated-mod' -and $_.enabled }).Count -eq 1) 'Unrelated activation changed.'

    # A later save must survive the default restore; no user data is involved.
    [IO.File]::WriteAllText((Join-Path $saves 'colony.sav'), 'later save fixture')
    $backups = @(Get-ChildItem -LiteralPath (Join-Path $oni 'geyser-backups') -Directory)
    Assert-True ($backups.Count -eq 1) 'Expected exactly one new fixture backup.'
    $backup = $backups[0]
    & (Join-Path $bundle 'Restore.ps1') -BackupPath $backup.FullName
    Assert-True (([Convert]::ToBase64String([IO.File]::ReadAllBytes($modsPath))) -eq ([Convert]::ToBase64String($originalSettings))) 'Default restore did not restore exact original activation bytes.'
    Assert-True ([IO.File]::ReadAllText((Join-Path $saves 'colony.sav')) -eq 'later save fixture') 'Default restore rolled back a later save.'
    Assert-True ([IO.File]::ReadAllText((Join-Path $local 'previous.txt')) -eq 'previous local version') 'Previous local folder was not restored.'
    Write-Output ('PASS upgrade/restore ' + $mode + ' activation, title, IDs, unrelated mod and later save')
}
Write-Output ('Fixture artifacts retained at ' + $scratch)
