param(
    [Parameter(Mandatory=$true)][string]$GameManaged,
    [Parameter(Mandatory=$true)][string]$CecilPath,
    [Parameter(Mandatory=$true)][string]$HelperPath,
    [Parameter(Mandatory=$true)][string]$PatchedModPath
)
$ErrorActionPreference = 'Stop'
Add-Type -LiteralPath (Resolve-Path -LiteralPath $CecilPath).Path
$mod = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Resolve-Path -LiteralPath $HelperPath).Path)
$upstream = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Resolve-Path -LiteralPath $PatchedModPath).Path)
$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $GameManaged 'Assembly-CSharp.dll'))

function Expect-Member($type, [string]$methodName, [string]$expected) {
    $methods = @($type.Methods | Where-Object Name -eq $methodName)
    if (!$methods.Count -or !($methods | ForEach-Object {$_.Body.Instructions} | Where-Object {
        $_.Operand -is [Mono.Cecil.MemberReference] -and $_.Operand.FullName.Contains($expected)
    })) { throw "Missing reference to $expected in $($type.FullName)::$methodName" }
}

try {
    $config = $game.MainModule.GetType('SmallReefGeyserConfig')
    Expect-Member $config 'GetRequiredDlcIds' 'DlcManager::DLC5'
    Expect-Member $config 'CreatePrefab' 'AddOrGetDef<BreathingGeyser/Def>'
    Expect-Member $config 'CreatePrefab' 'BuildingAttachPoint::points'

    $fissure = $game.MainModule.GetType('UnderwaterVentConfig')
    $drill = $game.MainModule.GetType('UnderwaterVentDrillConfig')
    $drillLayer = ($game.MainModule.GetType('ObjectLayer').Fields |
        Where-Object Name -eq 'AttachableBuilding').Constant
    Expect-Member $fissure 'GetRequiredDlcIds' 'DlcManager::DLC5'
    Expect-Member $fissure 'CreatePrefab' 'AddOrGetDef<UnderwaterVent/Def>'
    Expect-Member $fissure 'CreatePrefab' 'BuildingAttachPoint::points'
    Expect-Member $fissure 'CreatePrefab' 'GameTags::UnderwaterVentDrill'
    Expect-Member $drill 'CreateBuildingDef' 'GameTags::UnderwaterVentDrill'
    if (!($drill.Methods | Where-Object Name -eq 'CreateBuildingDef' | ForEach-Object {$_.Body.Instructions} |
        Where-Object { $_.Operand.Name -eq 'ObjectLayer' -and $_.Previous.Operand -eq $drillLayer })) {
        throw 'Marine Drill plans no longer occupy the verified attachment layer.'
    }
    Expect-Member ($game.MainModule.GetType('UnderwaterVent/Instance')) 'get_IsBlocked' 'get_BuildUpProgress'
    Expect-Member ($game.MainModule.GetType('UnderwaterVent/Instance')) 'EruptionUpdate' 'BubbleManager::SpawnBubble'
    Expect-Member ($game.MainModule.GetType('UnderwaterVent/Instance')) 'SpawnSolidDebri' 'UnderwaterVent/Data::SolidMass'

    $morph = $mod.MainModule.GetType('CustomizeGeyserPortable.NativeFeatureMorph')
    Expect-Member $morph 'IsAquaticContentAvailable' 'DlcManager::IsContentSubscribed'
    Expect-Member $morph 'IsAquaticContentAvailable' 'Game::IsDlcActiveForCurrentSave'
    Expect-Member $morph 'Install' 'SmallReefGeyserConfig'
    Expect-Member $morph 'Install' 'UnderwaterVentConfig'
    Expect-Member $morph 'AttachNativeMorph' 'AddOrGet<Prioritizable>'
    Expect-Member $morph 'GetDestination' 'NativeFeatureMorph::IsAquaticContentAvailable'
    Expect-Member $morph 'GetDestination' 'Assets::GetPrefab'
    Expect-Member $morph 'GetNativeBlockReason' 'Storage::MassStored'
    Expect-Member $morph 'GetNativeBlockReason' 'UnderwaterVent/Instance::get_IsBlocked'
    Expect-Member $morph 'GetNativeBlockReason' 'OilReservoirMorph::GetDestinationBlockReason'
    Expect-Member $morph 'HasAquaticAttachment' 'BuildingAttachPoint/HardPoint::attachedBuilding'
    Expect-Member $morph 'HasAquaticAttachment' 'Grid/ObjectLayerIndexer::get_Item'
    Expect-Member $morph 'TryNativeConversion' 'OilReservoirMorph::TryReplaceSource'
    Expect-Member $morph 'GetMorphTypes' 'NativeFeatureMorph::IsAquaticContentAvailable'
    Expect-Member $morph 'GetMorphTypes' 'ReservoirVariants::GetRegisteredDestinationIds'
    Expect-Member $morph 'AddAquaticOption' 'GeyserConfigurator/GeyserType::requiredDlcIds'
    $options = $morph.Methods | Where-Object Name -eq 'BuildMorphTypes'
    $createCopy = $options.Body.Instructions | Where-Object {
        $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Newobj -and $_.Operand.FullName.Contains('System.Collections.Generic.List')
    } | Select-Object -First 1
    $add = $options.Body.Instructions | Where-Object {
        $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.DeclaringType.FullName.Contains('System.Collections.Generic.List') -and $_.Operand.Name -eq 'Add'
    } | Select-Object -First 1
    if (!$createCopy -or !$add -or $createCopy.Offset -ge $add.Offset) {
        throw 'Tidal alias must be appended to a copy of the morph list.'
    }

    $upstreamMorph = $upstream.MainModule.GetType('CustomizeGeyser.GeyserMorph')
    foreach ($method in 'OnSpawn', 'NextGeyser', 'UpdateButton', 'OnCompleteWork') {
        Expect-Member $upstreamMorph $method 'CustomizeGeyser.GeyserInfo::get_GeyserTypes()'
    }
    $entry = $upstream.MainModule.GetType('CustomizeGeyser.FumiKMod')
    Expect-Member $entry 'OnAllModsLoaded' 'NativeFeatureMorph::Install'
    'PASS: stock DLC5 tidal and fissure prefabs, active-save gating, isolated morph entries, native attachment and stored resource checks and replacement path.'
}
finally { $mod.Dispose(); $upstream.Dispose(); $game.Dispose() }
