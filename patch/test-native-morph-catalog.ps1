param(
    [Parameter(Mandatory=$true)][string]$GameManaged,
    [Parameter(Mandatory=$true)][string]$HelperPath
)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Core') { throw 'Use PowerShell 7 (pwsh) with the current game assemblies.' }

foreach ($file in 'UnityEngine.CoreModule.dll', '0Harmony.dll', 'Assembly-CSharp-firstpass.dll', 'Assembly-CSharp.dll') {
    [void][Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath (Join-Path $GameManaged $file)).Path)
}
$helper = [Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $HelperPath).Path)
$flags = [Reflection.BindingFlags]'Static, NonPublic'
$catalog = $helper.GetType('CustomizeGeyserPortable.NativeFeatureMorph', $true).GetMethod('BuildMorphTypes', $flags)
$reservoir = $helper.GetType('CustomizeGeyserPortable.ReservoirVariants', $true)
$labels = $helper.GetType('CustomizeGeyserPortable.MorphLabels', $true)
$list = [Activator]::CreateInstance($catalog.GetParameters()[0].ParameterType)
$geyserType = $list.GetType().GetGenericArguments()[0]
$idField = $geyserType.GetField('id')
$configRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'config'
$configuredIds = @(foreach ($file in 'CustomizeGeyser.json', 'expansion-geysers.json') {
    (Get-Content -LiteralPath (Join-Path $configRoot $file) -Raw | ConvertFrom-Json).Geysers.id
})
if ($configuredIds.Count -ne 57) { throw 'Unexpected shipped configureable geyser count.' }
function Add-Configured([string]$id) {
    $entry = [Activator]::CreateInstance($geyserType)
    $idField.SetValue($entry, $id)
    $list.Add($entry)
}
foreach ($id in $configuredIds + @('molten_niobium', 'GeyserGeneric_molten_niobium', 'SmallReefGeyser', 'OniReservoirMagma')) {
    Add-Configured $id
}

$getReservoirId = $reservoir.GetMethod('GetDestinationId', $flags)
$getReservoirName = $reservoir.GetMethod('GetChineseName', $flags)
$getName = $labels.GetMethod('GetName', $flags)
$reservoirCount = $reservoir.GetProperty('SelectionCount', $flags).GetValue($null)
$reservoirIds = [string[]]@(for ($i = 0; $i -lt $reservoirCount; $i++) {
    $getReservoirId.Invoke($null, @($i))
})
$expectedReservoirs = @('OniReservoirPetroleum', 'OniReservoirMagma', 'OniReservoirMoltenCopper',
    'OniReservoirMoltenIron', 'OniReservoirWater', 'OniReservoirPollutedWater', 'OniReservoirBrine',
    'OniReservoirHydrogen', 'OniReservoirCarbonDioxide', 'OniReservoirOxygen', 'OilWell')
if (($expectedReservoirs -join ',') -cne ($reservoirIds -join ',')) { throw 'Native reservoir IDs or sequence changed.' }

function Assert-Catalog([bool]$activeTide, [string[]]$expected) {
    $args = [object[]]::new(3)
    $args[0] = $list
    $args[1] = $reservoirIds
    $args[2] = $activeTide
    $morphTypes = $catalog.Invoke($null, $args)
    $actual = @($morphTypes | ForEach-Object { $idField.GetValue($_) })
    if (($actual -join ',') -cne ($expected -join ',')) { throw 'The derived morph catalog differs from the expected ordered IDs.' }
    for ($i = 0; $i -lt $reservoirCount; $i++) {
        $id = $reservoirIds[$i]
        $restoreId = $labels.GetMethod('Normalize').Invoke($null, @('geyser_' + $id))
        $index = [Array]::IndexOf($actual, $restoreId)
        if ($index -lt 0 -or $actual[$index] -cne $id) { throw "Could not restore a saved reservoir target: $id" }
        $name = $getReservoirName.Invoke($null, @($i))
        $labels.GetMethod('Register', $flags).Invoke($null, @($id, $name))
        $display = $getName.Invoke($null, @($actual[$index], 'fallback', $true))
        if ($display -cne $name) { throw "Invalid Chinese label for $id" }
        $english = $getName.Invoke($null, @($actual[$index], 'fallback', $false))
        if ($english -notmatch ' Reservoir$') { throw "Invalid English label for $id" }
    }
}
Assert-Catalog $false ($configuredIds + $expectedReservoirs)
Assert-Catalog $true ($configuredIds + $expectedReservoirs + @('SmallReefGeyser'))
if ($list.Count -ne 61 -or $idField.GetValue($list[57]) -cne 'molten_niobium' -or
    $idField.GetValue($list[59]) -cne 'SmallReefGeyser') { throw 'The upstream registry was modified.' }
Add-Configured 'player_custom_geyser'
Assert-Catalog $false ($configuredIds + @('player_custom_geyser') + $expectedReservoirs)

Write-Output 'PASS: 68/69 unique shipped morph options, all 11 native reservoirs, DLC-gated tide, bilingual labels, saved IDs, duplicate removal and unchanged configured registry.'
