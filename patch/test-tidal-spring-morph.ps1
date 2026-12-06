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

    $morph = $mod.MainModule.GetType('CustomizeGeyserPortable.NativeFeatureMorph')
    Expect-Member $morph 'IsTidalContentAvailable' 'DlcManager::IsContentSubscribed'
    Expect-Member $morph 'IsTidalContentAvailable' 'Game::IsDlcActiveForCurrentSave'
    Expect-Member $morph 'GetTidalPrefab' 'SmallReefGeyserConfig::ID'
    Expect-Member $morph 'GetTidalPrefab' 'Assets::GetPrefab'
    Expect-Member $morph 'GetNativeBlockReason' 'Storage::MassStored'
    Expect-Member $morph 'GetNativeBlockReason' 'OilReservoirMorph::GetDestinationBlockReason'
    Expect-Member $morph 'HasTidalAttachment' 'BuildingAttachPoint/HardPoint::attachedBuilding'
    Expect-Member $morph 'HasTidalAttachment' 'Grid/ObjectLayerIndexer::get_Item'
    Expect-Member $morph 'TryNativeConversion' 'OilReservoirMorph::TryReplaceSource'
    Expect-Member $morph 'GetMorphTypes' 'NativeFeatureMorph::GetTidalPrefab'
    Expect-Member $morph 'GetMorphTypes' 'ReservoirVariants::GetRegisteredDestinationIds'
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
    'PASS: stock DLC5 tidal prefab, active-save gating, isolated morph option, native attachment/storage checks and replacement path.'
}
finally { $mod.Dispose(); $upstream.Dispose(); $game.Dispose() }
