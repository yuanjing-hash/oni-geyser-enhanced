param(
    [Parameter(Mandatory = $true)][string]$GameManaged,
    [Parameter(Mandatory = $true)][string]$CecilPath,
    [Parameter(Mandatory = $true)][string]$HelperPath,
    [string]$SourceMod = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Klei/OxygenNotIncluded/mods/Steam/1861107947/CustomizeGeyser.dll')
)
$ErrorActionPreference = 'Stop'
Add-Type -LiteralPath $CecilPath

function Get-Method($type, [string]$name) {
    $methods = @($type.Methods | Where-Object Name -eq $name)
    if ($methods.Count -ne 1 -or !$methods[0].HasBody) {
        throw "Expected one method body: $($type.FullName)::$name"
    }
    return $methods[0]
}

function Find-Call($method, [string]$callee) {
    $found = $method.Body.Instructions | Where-Object {
        $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.FullName.Contains($callee)
    } | Select-Object -First 1
    if (!$found) { throw "Expected call to $callee in $($method.FullName)" }
    return $found
}

$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $GameManaged 'Assembly-CSharp.dll'))
$upstream = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($SourceMod)
$helper = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($HelperPath)
try {
    $oil = Get-Method ($game.MainModule.GetType('OilWellConfig')) 'CreatePrefab'
    $cap = Get-Method ($game.MainModule.GetType('OilWellCapConfig')) 'CreateBuildingDef'
    $attachableLayer = ($game.MainModule.GetType('ObjectLayer').Fields |
        Where-Object Name -eq 'AttachableBuilding').Constant
    [void](Find-Call $oil 'BuildingAttachPoint')
    if (!($cap.Body.Instructions | Where-Object { $_.Operand.Name -eq 'ObjectLayer' -and $_.Previous.Operand -eq $attachableLayer })) {
        throw 'OilWellCap no longer uses the expected attachment layer.'
    }
    $capSetup = Get-Method ($game.MainModule.GetType('OilWellCapConfig')) 'ConfigureBuildingTemplate'
    $output = Find-Call $capSetup 'OutputElement::.ctor'
    $outputInputs = $capSetup.Body.Instructions | Where-Object { $_.Offset -lt $output.Offset } | Select-Object -Last 12
    if (!($outputInputs | Where-Object { $_.OpCode.Code -eq 'Ldc_R4' -and [Math]::Abs($_.Operand - 363.15) -lt 0.0001 }) -or
        !($outputInputs | Where-Object { $_.OpCode.Code -eq 'Ldc_R4' -and [Math]::Abs($_.Operand - 3.3333333) -lt 0.00001 })) {
        throw 'The verified oil-well product temperature or eruption flow changed.'
    }

    $morph = $upstream.MainModule.GetType('CustomizeGeyser.GeyserMorph')
    if ($morph.BaseType.FullName -ne 'Workable') { throw 'Upstream morph no longer extends Workable.' }
    $upstreamChange = Get-Method $morph 'ChangeGeyserElement'
    $activate = Find-Call $upstreamChange 'GameObject::SetActive'
    $retire = Find-Call $upstreamChange 'TracesExtesions::DeleteObject'
    if ($activate.Offset -ge $retire.Offset) { throw 'The upstream morph retires its source before activating its destination.' }

    $patch = $helper.MainModule.GetType('CustomizeGeyserPortable.OilReservoirMorph')
    if ($null -eq $patch) { throw 'Missing stock OilWell support in helper.' }
    $attach = Get-Method $patch 'AddMorphToOilWell'
    $enabled = Find-Call $attach 'OilReservoirMorph::MorphIsEnabled'
    $add = Find-Call $attach 'GameObject::AddComponent'
    if ($enabled.Offset -ge $add.Offset) { throw 'Stock OilWell attachment must honor the morph setting first.' }
    $variants = $helper.MainModule.GetType('CustomizeGeyserPortable.ReservoirVariants')
    if ($null -eq $variants) { throw 'Missing pumpable reservoir variants.' }
    $guard = Get-Method $variants 'GetSourceBlockReason'
    [void](Find-Call $guard 'OccupyArea::GetOccupiedGridCells')
    $footprint = Get-Method $patch 'GetDestinationBlockReason'
    foreach ($required in 'Grid::IsVisible', 'OccupyArea::get_OccupiedCellsOffsets', 'Grid::XYToCell', 'Grid::IsSolidCell') {
        [void](Find-Call $footprint $required)
    }
    if (!($guard.Body.Instructions | Where-Object { $_.Operand.Name -eq 'attachedBuilding' }) -or
        !($guard.Body.Instructions | Where-Object { $_.OpCode.Code -eq 'Ldc_I4_S' -and $_.Operand -eq $attachableLayer })) {
        throw 'The guard must check both hard-point links and attachment-layer occupancy.'
    }
    $nativeMorph = $helper.MainModule.GetType('CustomizeGeyserPortable.NativeFeatureMorph')
    foreach ($guardEntry in 'ShowBlockedNativeMorph', 'AllowNativeWorkOrder', 'TryNativeConversion') {
        $method = Get-Method $nativeMorph $guardEntry
        $nativeOnly = Find-Call $method 'NativeFeatureMorph::NeedsNativeConversion'
        $placement = Find-Call $method 'NativeFeatureMorph::GetNativeBlockReason'
        if ($nativeOnly.Offset -ge $placement.Offset) { throw "Native feature scope missing in $guardEntry." }
    }
    [void](Find-Call (Get-Method $nativeMorph 'GetNativeBlockReason') 'ReservoirVariants::GetSourceBlockReason')
    [void](Find-Call (Get-Method $variants 'GetSwitchBlockReason') 'ReservoirVariants::GetSourceBlockReason')
    if ($patch.Methods | Where-Object Name -ne 'TryReplaceSource' | ForEach-Object { $_.Body.Instructions } |
        Where-Object { $_.Operand -is [Mono.Cecil.MethodReference] -and
        ($_.Operand.Name -eq 'Destroy' -or $_.Operand.Name -eq 'DeleteObject' -or $_.Operand.Name -eq 'KDestroyGameObject') }) {
        throw 'The stock guard must not remove oil-well machinery outside the replacement transaction.'
    }

    Write-Output 'PASS: stock OilWell attachment, oil output data, morph toggle and final cap/placement guards against build 766087.'

    [void](Find-Call (Get-Method $variants 'SelectGeneratedVariant') 'String::Equals')
    $createVariants = Get-Method ($helper.MainModule.GetType('CustomizeGeyserPortable.ReservoirVariants/ReservoirVariantConfig')) 'CreatePrefabs'
    [void](Find-Call $createVariants 'BuildingAttachPoint/HardPoint::.ctor')
    [void](Find-Call $createVariants 'OilReservoirMorph::AddMorphToOilWell')

    $recipe = Get-Method $variants 'BindRecipe'
    [void](Find-Call $recipe 'BuildingAttachPoint::AcceptsAttachment')
    [void](Find-Call $recipe 'Array::Clone')
    $powerFields = @('elementHash', 'minOutputTemperature', 'gasElement', 'gasTemperature', 'outputElements')
    foreach ($field in $powerFields) {
        if (!($recipe.Body.Instructions | Where-Object { $_.OpCode.Code -eq 'Stfld' -and $_.Operand.Name -eq $field })) {
            throw "Expected per-cap recipe field: $field"
        }
    }
    if ($recipe.Body.Instructions | Where-Object { $_.OpCode.Code -eq 'Stfld' -and
        $_.Operand.Name -in @('storeOutput', 'outputElementOffset', 'massGenerationRate') }) {
        throw 'Ground outlet and original cap flow must be preserved.'
    }

    $expected = @{
        OniReservoirPetroleum = @('Petroleum', 348.15, 'Methane', 573.15)
        OniReservoirMagma = @('Magma', 2000, 'CarbonDioxide', 293.15)
        OniReservoirMoltenCopper = @('MoltenCopper', 2500, 'ChlorineGas', 293.15)
        OniReservoirMoltenIron = @('MoltenIron', 2800, 'Hydrogen', 293.15)
        OniReservoirWater = @('Water', 293.15, 'Oxygen', 293.15)
        OniReservoirPollutedWater = @('DirtyWater', 293.15, 'ContaminatedOxygen', 293.15)
        OniReservoirBrine = @('Brine', 293.15, 'ChlorineGas', 293.15)
        OniReservoirHydrogen = @('Water', 293.15, 'Hydrogen', 293.15)
        OniReservoirCarbonDioxide = @('Water', 293.15, 'CarbonDioxide', 293.15)
        OniReservoirOxygen = @('Water', 293.15, 'Oxygen', 293.15)
    }
    $simHashes = @{}
    foreach ($field in $game.MainModule.GetType('SimHashes').Fields | Where-Object HasConstant) {
        $simHashes[$field.Constant] = $field.Name
    }
    $assets = Join-Path (Split-Path -Parent $GameManaged) 'StreamingAssets/elements'
    $liquids = Get-Content -LiteralPath (Join-Path $assets 'liquid.yaml') -Raw
    $gases = Get-Content -LiteralPath (Join-Path $assets 'gas.yaml') -Raw
    function Assert-NativePhase([string]$yaml, [string]$element, [double]$temperature) {
        $escaped = [regex]::Escape($element)
        $match = [regex]::Match($yaml, "(?ms)^\s*-\s*elementId:\s*$escaped\b[^\r\n]*\r?\n(?<body>.*?)(?=^\s*-\s*elementId:|\z)")
        if (!$match.Success) { throw "Expected a native element in this phase: $element" }
        $fields = $match.Groups['body'].Value
        if ($fields -match '(?m)^\s*lowTemp:\s*([0-9.]+)' -and $temperature -le [double]$Matches[1]) {
            throw "$element is below the native phase threshold."
        }
        if ($fields -match '(?m)^\s*highTemp:\s*([0-9.]+)' -and $temperature -ge [double]$Matches[1]) {
            throw "$element is above the native phase threshold."
        }
    }

    $constructor = Get-Method $variants '.cctor'
    $entries = @($constructor.Body.Instructions | Where-Object { $_.OpCode.Code -eq 'Newobj' -and
        $_.Operand.DeclaringType.Name -eq 'Reservoir' })
    if ($entries.Count -ne $expected.Count) { throw 'Unexpected count of pumpable reservoir species.' }
    foreach ($entry in $entries) {
        $id = $entry.Previous.Previous.Previous.Previous.Previous.Previous.Operand
        $expectedEntry = $expected[$id]
        $liquid = $simHashes[$entry.Previous.Previous.Previous.Previous.Operand]
        $liquidTemp = $entry.Previous.Previous.Previous.Operand
        $gas = $simHashes[$entry.Previous.Previous.Operand]
        $gasTemp = $entry.Previous.Operand
        if (!$expectedEntry -or $liquid -ne $expectedEntry[0] -or $gas -ne $expectedEntry[2] -or
            [Math]::Abs($liquidTemp - $expectedEntry[1]) -ge 0.0001 -or
            [Math]::Abs($gasTemp - $expectedEntry[3]) -ge 0.0001) {
            throw "Reservoir recipe differs from the intended phase or pressure gas: $id."
        }
        Assert-NativePhase $liquids $liquid $liquidTemp
        Assert-NativePhase $gases $gas $gasTemp
    }
    Write-Output 'PASS: all ten pumpable recipes match native liquid/gas phase ranges and preserve the original ground outlet.'
}
finally {
    $game.Dispose()
    $upstream.Dispose()
    $helper.Dispose()
}
