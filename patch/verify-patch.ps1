param(
    [string]$CecilPath = (Join-Path $env:USERPROFILE 'AppData\Local\oni-moono\versioned\player\2026.12.03.01\Mono.Cecil.dll')
)
$ErrorActionPreference = 'Stop'
Add-Type -Path $CecilPath
Add-Type -Path (Join-Path $PSScriptRoot 'CustomizeGeyserPortable.dll')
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
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PSScriptRoot 'CustomizeGeyser.dll'))
$morph = $assembly.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserMorph'
foreach ($pair in @(@('OnSpawn', 'Normalize'), @('OnSpawn', 'Audit'), @('UpdateButton', 'Format'), @('NextGeyser', 'Refresh'))) {
    $method = $morph.Methods | Where-Object Name -eq $pair[0]
    if (!($method.Body.Instructions | Where-Object { $_.Operand.Name -eq $pair[1] })) {
        throw "Missing binary hook $($pair -join '/')."
    }
}
if ($assembly.Name.Name -ne 'CustomizeGeyser') { throw 'Serialized assembly identity changed.' }
$assembly.Dispose()
'PASS 51 distinct Chinese target names, 153 saved ID forms, ordinal bounds, future-type fallback, preserved assembly identity and four binary hooks.'
