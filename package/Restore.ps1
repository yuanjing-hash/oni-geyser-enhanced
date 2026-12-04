param(
    [Parameter(Mandatory = $true)][string]$BackupPath,
    [switch]$RestoreSaves
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Process -Name OxygenNotIncluded, OniMoono -ErrorAction SilentlyContinue) {
    throw '请先退出《缺氧》，再运行恢复程序。'
}
$BackupPath = (Resolve-Path -LiteralPath $BackupPath).Path
$manifest = Get-Content -LiteralPath (Join-Path $BackupPath 'backup-manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$receiptPath = Join-Path $BackupPath 'installation-complete.json'
$receipt = $null
if (Test-Path -LiteralPath $receiptPath) { $receipt = Get-Content -LiteralPath $receiptPath -Raw -Encoding UTF8 | ConvertFrom-Json }
$oniRoot = [IO.Path]::GetFullPath($manifest.oniRoot)
$allowedPaths = @('mods\mods.json', 'mods\CustomizeGeyser.json', 'mods\local\CustomizeGeyserComplete', 'save_files', 'cloud_save_files')
foreach ($file in $manifest.files) {
    $backupFile = [IO.Path]::GetFullPath((Join-Path $BackupPath $file.path))
    if (!$backupFile.StartsWith($BackupPath + '\', [StringComparison]::OrdinalIgnoreCase)) { throw '备份文件路径越界。' }
    if ((Get-FileHash -LiteralPath $backupFile -Algorithm SHA256).Hash -ne $file.sha256) {
        throw "备份内容校验失败 $($file.path)"
    }
}
$displaced = Join-Path $BackupPath ('before-restore-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $displaced -Force | Out-Null
foreach ($relative in $allowedPaths) {
    if ($relative -in @('save_files', 'cloud_save_files') -and !$RestoreSaves) { continue }
    $record = @($manifest.paths | Where-Object { $_.path -eq $relative }) | Select-Object -First 1
    if ($null -eq $record) { throw "备份记录缺少 $relative" }
    $target = [IO.Path]::GetFullPath((Join-Path $oniRoot $relative))
    if (!$target.StartsWith($oniRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw '恢复路径越界。' }
    $source = Join-Path $BackupPath $relative
    $retained = Join-Path $displaced $relative
    $modSettingsChanged = $null -ne $receipt -and (Test-Path -LiteralPath $target -PathType Leaf) -and
        $relative -eq 'mods\mods.json' -and (Get-FileHash -LiteralPath $target).Hash -ne $receipt.modsSha256
    if ($modSettingsChanged) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $retained) -Force | Out-Null
        Copy-Item -LiteralPath $target -Destination $retained
        $current = Get-Content -LiteralPath $target -Raw -Encoding UTF8 | ConvertFrom-Json
        $original = [pscustomobject]@{ mods = @() }
        if ($record.existed) { $original = Get-Content -LiteralPath $source -Raw -Encoding UTF8 | ConvertFrom-Json }
        $isAffected = {
            param($entry)
            ($entry.label.distribution_platform -eq 1 -and $entry.label.id -in @('1861107947', '3829424242')) -or
            ($entry.label.distribution_platform -eq 0 -and $entry.label.id -eq 'CustomizeGeyserComplete')
        }
        $current.mods = @($current.mods | Where-Object { !(& $isAffected $_) }) + @($original.mods | Where-Object { & $isAffected $_ })
        $current.mod_load_in_progress = $false
        $current | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $target -Encoding UTF8
        continue
    }
    if (Test-Path -LiteralPath $target) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $retained) -Force | Out-Null
        # Keep the current file or directory so restoration itself remains reversible.
        Move-Item -LiteralPath $target -Destination $retained
    }
    if ($record.existed) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
        Copy-Item -LiteralPath $source -Destination $target -Recurse
    }
}
Write-Host '配置和相关模组启用状态已经恢复。恢复前的文件已另外保留。'
Write-Host "保留目录 $displaced"
if ($RestoreSaves) { Write-Host '存档已经恢复到安装前备份。' }
