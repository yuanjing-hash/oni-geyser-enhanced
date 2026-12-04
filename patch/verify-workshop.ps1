param(
    [Parameter(Mandatory = $true)][string]$CecilPath,
    [Parameter(Mandatory = $true)][string]$PatchRoot
)
$ErrorActionPreference = 'Stop'
Add-Type -Path $CecilPath
$original = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PatchRoot 'CustomizeGeyser.dll'))
$helper = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PatchRoot 'CustomizeGeyserPortable.dll'))
try {
    if ($original.Name.Name -ne 'CustomizeGeyser' -or $helper.Name.Name -ne 'CustomizeGeyserPortable') { throw 'Assembly identity changed.' }
    $settings = $original.MainModule.Types | Where-Object FullName -eq 'Shared.BaseSettings`1'
    $cctor = $settings.Methods | Where-Object Name -eq '.cctor'
    $calls = @($cctor.Body.Instructions | Where-Object { $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Call })
    if ($calls.Count -ne 3 -or $calls[0].Operand.FullName -ne 'System.String Util::RootFolder()' -or
        $calls[1].Operand.FullName -ne 'System.Void CustomizeGeyserPortable.WorkshopEntry::Ensure(System.String)' -or
        $calls[2].Operand.Name -ne 'TryLoad') { throw 'Bootstrap must run before the sole singleton configuration read.' }
    if ($cctor.Body.Instructions[0] -ne $calls[0] -or $cctor.Body.Instructions[1] -ne $calls[1] -or $cctor.Body.ExceptionHandlers.Count -ne 0) {
        throw 'Bootstrap is not an unconditional first operation.'
    }
    $entry = $helper.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyserPortable.WorkshopEntry'
    $ensure = $entry.Methods | Where-Object Name -eq 'Ensure'
    $instructions = @($ensure.Body.Instructions)
    $names = @($instructions | ForEach-Object { if ($_.Operand) { $_.Operand.Name } })
    if ($names.IndexOf('CheckConflicts') -lt 0 -or $names.IndexOf('Prepare') -le $names.IndexOf('CheckConflicts') -or $names -notcontains 'IsEnabledForActiveDlc') {
        throw 'Active-DLC conflicts must be checked before any configuration write.'
    }
    $morph = $original.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserMorph'
    foreach ($pair in @(@('OnSpawn', 'Normalize'), @('OnSpawn', 'Audit'), @('UpdateButton', 'Format'), @('NextGeyser', 'Refresh'))) {
        $method = $morph.Methods | Where-Object Name -eq $pair[0]
        if (!($method.Body.Instructions | Where-Object { $_.Operand.Name -eq $pair[1] })) { throw "Missing retained patch $($pair -join '/')." }
    }
    $onAll = ($original.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.FumiKMod').Methods | Where-Object Name -eq 'OnAllModsLoaded'
    if (!$onAll.IsVirtual -or $onAll.IsNewSlot -or !($onAll.Body.Instructions | Where-Object { $_.Operand.FullName -eq 'System.Void CustomizeGeyserPortable.ModManagerCompatibility::Install(HarmonyLib.Harmony)' })) {
        throw 'The optional Mod Manager compatibility override was lost.'
    }
    $files = [ordered]@{}
    foreach ($name in @('CustomizeGeyser.dll','CustomizeGeyserPortable.dll')) {
        $files[$name] = (Get-FileHash -LiteralPath (Join-Path $PatchRoot $name) -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    $report = [ordered]@{
        schema_version = 1; status = 'passed'; version = '1.0.36.6'
        source_dll_sha256 = '6e8f5b81a9878668fecc86883b17bbd6502c456b07cebe3e5e3a419116c4e5bb'
        files = $files
        assertions = [ordered]@{ bootstrap_before_config = $true; active_dlc_conflicts_before_write = $true; source_identity_preserved = $true; previous_patches_preserved = $true }
    }
    $report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PatchRoot 'workshop-patch-validation.json') -Encoding UTF8
    'PASS Workshop bootstrap precedes singleton read; current-DLC conflicts precede config writes; saved identity and existing patches preserved.'
} finally {
    $original.Dispose()
    $helper.Dispose()
}
