param(
    [string]$OniRoot = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Klei\OxygenNotIncluded')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if (Get-Process -Name OxygenNotIncluded, OniMoono -ErrorAction SilentlyContinue) {
    throw '请先退出《缺氧》，再运行安装程序。'
}

$OniRoot = [IO.Path]::GetFullPath($OniRoot)
$payloadRoot = Join-Path $PSScriptRoot 'payload'
$sourceConfig = Join-Path $payloadRoot 'CustomizeGeyser.json'
$sourceMod = Join-Path $payloadRoot 'local\CustomizeGeyserComplete'
$config = Get-Content -LiteralPath $sourceConfig -Raw -Encoding UTF8 | ConvertFrom-Json
if (@($config.Geysers).Count -ne 51 -or @($config.Geysers.id | Select-Object -Unique).Count -ne 51) {
    throw '安装包的间歇泉配置未包含 51 个唯一类型，请重新解压完整安装包。'
}
foreach ($name in @('CustomizeGeyser.dll', 'CustomizeGeyserPortable.dll', 'mod.yaml', 'mod_info.yaml')) {
    if (!(Test-Path -LiteralPath (Join-Path $sourceMod $name) -PathType Leaf)) {
        throw "安装包缺少 $name，请重新解压完整安装包。"
    }
}

$backupRoot = Join-Path $OniRoot ('geyser-backups\' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
$backupPaths = @(
    'mods\mods.json',
    'mods\CustomizeGeyser.json',
    'mods\Steam\1861107947',
    'mods\Steam\3829424242',
    'mods\Steam\3820631720',
    'mods\local\CustomizeGeyserComplete',
    'save_files',
    'cloud_save_files'
)
$records = @()
foreach ($relative in $backupPaths) {
    $source = Join-Path $OniRoot $relative
    $exists = Test-Path -LiteralPath $source
    $records += [pscustomobject]@{ path = $relative; existed = [bool]$exists }
    if ($exists) {
        $destination = Join-Path $backupRoot $relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
        Copy-Item -LiteralPath $source -Destination $destination -Recurse -Force
    }
}
$hashes = @(Get-ChildItem -LiteralPath $backupRoot -Recurse -File | ForEach-Object {
    [pscustomobject]@{
        path = $_.FullName.Substring($backupRoot.Length + 1)
        sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        length = $_.Length
    }
})
$manifest = [pscustomobject]@{
    version = 1
    createdAt = (Get-Date).ToString('o')
    oniRoot = $OniRoot
    paths = $records
    files = $hashes
}
$manifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $backupRoot 'backup-manifest.json') -Encoding UTF8
# Complete and verify every backup before changing installed files.
foreach ($entry in $hashes) {
    $original = Join-Path $OniRoot $entry.path
    if ((Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash -ne $entry.sha256) {
        throw "备份校验失败或源文件发生变化，安装已停止。文件 $original"
    }
}
Write-Host "备份及 SHA256 校验完成，共 $($hashes.Count) 个文件。"
Write-Host "备份目录 $backupRoot"

$modsPath = Join-Path $OniRoot 'mods\mods.json'
if (Test-Path -LiteralPath $modsPath) {
    $modSettings = Get-Content -LiteralPath $modsPath -Raw -Encoding UTF8 | ConvertFrom-Json
} else {
    $modSettings = [pscustomobject]@{ version = 1; mods = @(); mod_load_in_progress = $false }
}
$originalCustomize = @($modSettings.mods | Where-Object { $_.label.distribution_platform -eq 1 -and $_.label.id -eq '1861107947' }) | Select-Object -First 1
$existingLocal = @($modSettings.mods | Where-Object { $_.label.distribution_platform -eq 0 -and $_.label.id -eq 'CustomizeGeyserComplete' }) | Select-Object -First 1
$dlcs = @('EXPANSION1_ID')
$baseEnabled = $true
# Upgrades inherit the installed local version's mode. Its Steam predecessor
# is already disabled after the first installation and is no longer the owner.
$activationSource = if ($null -ne $existingLocal) { $existingLocal } else { $originalCustomize }
if ($null -ne $activationSource) {
    $dlcs = @($activationSource.enabledForDlc)
    $baseEnabled = [bool]$activationSource.enabled
}
if ($dlcs.Count -eq 0 -and !$baseEnabled) { $dlcs = @('EXPANSION1_ID') }

foreach ($mod in $modSettings.mods) {
    if ($mod.label.distribution_platform -eq 1 -and $mod.label.id -in @('1861107947', '3829424242')) {
        $mod.enabled = $false
        $mod.enabledForDlc = @()
    }
}
$localEntry = [pscustomobject]@{
    label = [pscustomobject]@{
        distribution_platform = 0
        id = 'CustomizeGeyserComplete'
        title = '自定义间歇泉·原创动画中文版'
        version = 0
    }
    status = 1
    enabled = $baseEnabled
    enabledForDlc = $dlcs
    crash_count = 0
    reinstall_path = $null
    staticID = 'CustomizeGeyser'
}
$modSettings.mods = @($modSettings.mods | Where-Object {
    !($_.label.distribution_platform -eq 0 -and $_.label.id -eq 'CustomizeGeyserComplete')
}) + @($localEntry)
$modSettings.mod_load_in_progress = $false

try {
    $localParent = Join-Path $OniRoot 'mods\local'
    New-Item -ItemType Directory -Path $localParent -Force | Out-Null
    $targetMod = Join-Path $localParent 'CustomizeGeyserComplete'
    if (Test-Path -LiteralPath $targetMod) {
        # Exact resolved target, inside mods/local, is retained in this installation's backup.
        $resolved = (Resolve-Path -LiteralPath $targetMod).Path
        if ($resolved -ne [IO.Path]::GetFullPath($targetMod)) { throw '本地模组目录路径校验失败。' }
        Move-Item -LiteralPath $resolved -Destination (Join-Path $backupRoot 'displaced-local-mod')
    }
    Copy-Item -LiteralPath $sourceMod -Destination $targetMod -Recurse
    Copy-Item -LiteralPath $sourceConfig -Destination (Join-Path $OniRoot 'mods\CustomizeGeyser.json') -Force
    $modSettings | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $modsPath -Encoding UTF8
    foreach ($file in Get-ChildItem -LiteralPath $sourceMod -Recurse -File) {
        $relative = $file.FullName.Substring($sourceMod.Length + 1)
        $target = Join-Path $targetMod $relative
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
            throw "安装文件校验失败 $relative"
        }
    }
    if ((Get-FileHash -LiteralPath $sourceConfig).Hash -ne (Get-FileHash -LiteralPath (Join-Path $OniRoot 'mods\CustomizeGeyser.json')).Hash) {
        throw '配置安装校验失败。'
    }
} catch {
    $installationError = $_
    Write-Warning '安装中断，正在从完整备份恢复配置和本地模组。'
    & (Join-Path $PSScriptRoot 'Restore.ps1') -BackupPath $backupRoot
    throw $installationError
}

[pscustomobject]@{ installedAt = (Get-Date).ToString('o'); backup = $backupRoot; oniRoot = $OniRoot; modsSha256 = (Get-FileHash -LiteralPath $modsPath).Hash } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $backupRoot 'installation-complete.json') -Encoding UTF8
Write-Host '安装完成。启动游戏后查看本地模组“自定义间歇泉·原创动画中文版”。'
Write-Host '读取旧存档时保留当前启用的模组组合。转换目标按钮应显示中文及序号。'
Write-Host '恢复命令'
Write-Host "powershell -ExecutionPolicy Bypass -File `"$PSScriptRoot\Restore.ps1`" -BackupPath `"$backupRoot`""
