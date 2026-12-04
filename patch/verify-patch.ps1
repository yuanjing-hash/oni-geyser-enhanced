param(
    [Parameter(Mandatory = $true)][string]$CecilPath,
    [string]$ModManagerDll,
    [string]$PatchRoot = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
Add-Type -Path $CecilPath
Add-Type -Path (Join-Path $PatchRoot 'CustomizeGeyserPortable.dll')
$fixture = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'label-fixture.json') | ConvertFrom-Json
$items = @($fixture.PSObject.Properties)
$labels = [Collections.Generic.HashSet[string]]::new()
for ($index = 0; $index -lt $items.Count; $index++) {
    $item = $items[$index]
    foreach ($prefix in @('', 'geyser_', 'GeyserGeneric_')) {
        if ([CustomizeGeyserPortable.MorphLabels]::Normalize($prefix + $item.Name) -ne $item.Name) {
            throw "Saved ID normalization failed for $($item.Name)."
        }
    }
    $label = [CustomizeGeyserPortable.MorphLabels]::Format($item.Name, 'UNTRANSLATED', $index, $items.Count)
    if (!$label.Contains($item.Value) -or !$label.StartsWith(('[' + ($index + 1) + '/' + $items.Count + '] '))) {
        throw "Incorrect Chinese label for $($item.Name)."
    }
    if (!$labels.Add($label.Substring($label.IndexOf('] ') + 2))) {
        throw "Duplicate display name for $($item.Name)."
    }
}
if ($labels.Count -ne 51) { throw "Expected 51 distinct targets, got $($labels.Count)." }
if ([CustomizeGeyserPortable.MorphLabels]::Format('future_type', '未来类型', 51, 52) -ne '[52/52] 未来类型') {
    throw 'Additional runtime types lost their fallback label.'
}
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PatchRoot 'CustomizeGeyser.dll'))
$morph = $assembly.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserMorph'
foreach ($pair in @(@('OnSpawn', 'Normalize'), @('OnSpawn', 'Audit'), @('UpdateButton', 'Format'), @('NextGeyser', 'Refresh'))) {
    $method = $morph.Methods | Where-Object Name -eq $pair[0]
    if (!($method.Body.Instructions | Where-Object { $_.Operand.Name -eq $pair[1] })) {
        throw "Missing binary hook $($pair -join '/')."
    }
}
if ($assembly.Name.Name -ne 'CustomizeGeyser') { throw 'Serialized assembly identity changed.' }
$entry = $assembly.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.FumiKMod'
$hook = @($entry.Methods | Where-Object Name -eq 'OnAllModsLoaded')
if ($hook.Count -ne 1 -or !$hook[0].IsVirtual -or $hook[0].IsNewSlot -or $hook[0].ReturnType.FullName -ne 'System.Void') {
    throw 'The existing entry must override the base OnAllModsLoaded slot exactly once.'
}
$hook = $hook[0]
if ($hook.Parameters.Count -ne 2 -or $hook.Parameters[0].ParameterType.FullName -ne 'HarmonyLib.Harmony' -or $hook.Parameters[1].ParameterType.FullName -ne 'System.Collections.Generic.IReadOnlyList`1<KMod.Mod>') {
    throw 'The post-load override signature does not match the game contract.'
}
foreach ($target in @('System.Void KMod.UserMod2::OnAllModsLoaded(HarmonyLib.Harmony,System.Collections.Generic.IReadOnlyList`1<KMod.Mod>)', 'System.Void CustomizeGeyserPortable.ModManagerCompatibility::Install(HarmonyLib.Harmony)')) {
    if (@($hook.Body.Instructions | Where-Object { $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Call -and $_.Operand.FullName -eq $target }).Count -ne 1) {
        throw "Missing or repeated post-load hook: $target"
    }
}
$helper = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PatchRoot 'CustomizeGeyserPortable.dll'))
$compat = $helper.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyserPortable.ModManagerCompatibility'
$prefix = $compat.Methods | Where-Object Name -eq 'BeforeSortButtons'
if (!$prefix.IsStatic -or $prefix.ReturnType.FullName -ne 'System.Boolean' -or $prefix.Parameters.Count -ne 1 -or $prefix.Parameters[0].Name -ne '__instance') {
    throw 'Invalid Harmony instance-prefix signature.'
}
$livenessChecks = @($prefix.Body.Instructions | Where-Object { $_.Operand.FullName -eq 'System.Boolean UnityEngine.Object::op_Implicit(UnityEngine.Object)' })
if ($livenessChecks.Count -ne 2 -or $prefix.Body.ExceptionHandlers.Count -ne 0) {
    throw 'The production prefix must check both Unity object lifetimes without swallowing exceptions.'
}
if ($helper.MainModule.AssemblyReferences | Where-Object Name -eq 'Mod Manager') {
    throw 'The helper must not depend on Mod Manager at assembly load time.'
}
$helper.Dispose()
$assembly.Dispose()

if (!$ModManagerDll) {
    $ModManagerDll = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Klei\OxygenNotIncluded\mods\Steam\1843965353\Mod Manager.dll'
}
if (Test-Path -LiteralPath $ModManagerDll -PathType Leaf) {
    $manager = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($ModManagerDll)
    $builder = $manager.MainModule.Types | Where-Object FullName -eq 'Ony.OxygenNotIncluded.ModManager.ModVisualBuilder'
    $sort = @($builder.Methods | Where-Object { $_.Name -eq 'SortButtons' -and $_.Parameters.Count -eq 0 })
    $root = $builder.Fields | Where-Object Name -eq 'RootContainer'
    $update = $builder.Properties | Where-Object Name -eq 'UpdateButton'
    $buttonType = $manager.MainModule.Types | Where-Object FullName -eq 'Ony.OxygenNotIncluded.ModManager.ButtonInfo'
    $buttonObject = $buttonType.Properties | Where-Object Name -eq 'GameObject'
    if ($sort.Count -ne 1 -or $sort[0].IsStatic -or $sort[0].HasGenericParameters -or $sort[0].ReturnType.FullName -ne 'System.Void' -or
        !$root -or $root.IsStatic -or $root.FieldType.FullName -ne 'UnityEngine.GameObject' -or
        !$update.GetMethod -or $update.GetMethod.IsStatic -or $update.Parameters.Count -ne 0 -or $update.PropertyType.FullName -ne $buttonType.FullName -or
        !$buttonObject.GetMethod -or $buttonObject.GetMethod.IsStatic -or $buttonObject.Parameters.Count -ne 0 -or $buttonObject.PropertyType.FullName -ne 'UnityEngine.GameObject') {
        throw 'Installed Mod Manager does not match the compatibility member contract.'
    }
    $manager.Dispose()
    'PASS installed Mod Manager member signatures match the optional guard.'
} else {
    'SKIP installed Mod Manager metadata check (not present at requested path).'
}
'PASS 51 Chinese targets, 153 saved ID forms, preserved identity, six binary calls, base post-load override, Unity liveness and optional dependency boundary.'
