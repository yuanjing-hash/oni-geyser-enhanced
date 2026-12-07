param(
    [Parameter(Mandatory=$true)][string]$GameManaged,
    [Parameter(Mandatory=$true)][string]$CecilPath,
    [Parameter(Mandatory=$true)][string]$HelperPath
)
$ErrorActionPreference = 'Stop'
Add-Type -LiteralPath (Resolve-Path -LiteralPath $CecilPath).Path
$helper = (Resolve-Path -LiteralPath $HelperPath).Path
$mod = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($helper)
$gamePath = Join-Path $GameManaged 'Assembly-CSharp.dll'
$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($gamePath)

function Expect-Call($type, [string]$methodName, [string]$expected) {
    $methods = @($type.Methods | Where-Object Name -eq $methodName)
    if (!$methods.Count -or !($methods | ForEach-Object {$_.Body.Instructions} | Where-Object {
        $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.FullName.Contains($expected)
    })) { throw "Missing call to $expected in $($type.FullName)::$methodName" }
}

try {
    $runtime = $mod.MainModule.GetType('CustomizeGeyserPortable.FoodGeyserRuntime')
    $output = $mod.MainModule.GetType('CustomizeGeyserPortable.FoodGeyserOutput')
    Expect-Call $runtime 'AttachFoodOutput' '::AddOrGet<CustomizeGeyserPortable.FoodGeyserOutput>(UnityEngine.GameObject)'
    Expect-Call $runtime 'AllowHighlanderReplacement' '::HasRemainingMapWeight(HashedString,HashedString[],System.Int32[])'
    $describe = $runtime.Methods | Where-Object Name -eq 'DescribeFoodOutput'
    if (!($describe.Body.Instructions | Where-Object {
        $_.Operand -is [Mono.Cecil.MethodReference] -and
        $_.Operand.FullName -eq 'System.String CustomizeGeyserPortable.WorkshopLocalization::Text(System.String,System.String)' -and
        $_.Previous.Operand -eq '{0}: {1}, {2}' -and
        $_.Previous.Previous.Operand -eq '{0}：{1}，{2}'
    })) { throw 'Food output must format name, rate and temperature with locale-specific punctuation.' }
    Expect-Call $output 'Sim200ms' '::get_IsSimActive()'
    Expect-Call $output 'Sim200ms' '::SetOutletBlocked(ElementEmitter,System.Boolean)'
    Expect-Call $output 'Sim200ms' '::set_InternalTemperature(System.Single)'
    Expect-Call $output 'Sim200ms' '::set_Units(System.Single)'
    Expect-Call $output 'ResolveIngredient' '::HasTag(Tag)'
    Expect-Call ($game.MainModule.GetType('ColdWheatConfig')) 'CreatePrefab' 'EntityTemplates::CreateAndRegisterSeedForPlantAsFood('
    foreach ($prefab in 'MushroomConfig', 'SpiceNutConfig') {
        Expect-Call ($game.MainModule.GetType($prefab)) 'CreatePrefab' 'EntityTemplates::ExtendEntityToFood(UnityEngine.GameObject,EdiblesManager/FoodInfo)'
    }
    $vanillaCreate = @($game.MainModule.GetType('EntityTemplates').Methods | Where-Object Name -eq 'CreateLooseEntity')[0]
    if (!($vanillaCreate.Body.Instructions | Where-Object {
        $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Ldc_R4 -and $_.Operand -eq [single]293 -and
        $_.Next.Operand -is [Mono.Cecil.MethodReference] -and $_.Next.Operand.Name -eq 'CreateBasicEntity'
    })) { throw 'Vanilla food prefab initial temperature baseline changed.' }
}
finally { $mod.Dispose(); $game.Dispose() }

foreach ($file in 'UnityEngine.SharedInternalsModule.dll', 'UnityEngine.CoreModule.dll', 'Assembly-CSharp-firstpass.dll') {
    [Reflection.Assembly]::LoadFrom((Join-Path $GameManaged $file)) | Out-Null
}
[Reflection.Assembly]::LoadFrom($gamePath) | Out-Null
$implementation = [Reflection.Assembly]::LoadFrom($helper).GetType('CustomizeGeyserPortable.FoodGeyserOutput', $true)
$batch = $implementation.GetMethod('GetBatchSize', [Reflection.BindingFlags]'Static,NonPublic')

function Check-Batch([double]$carry, [float]$rate, [float]$dt, [float]$mass, [int]$count, [double]$remaining) {
    $args = [object[]]@($carry, $rate, $dt, $mass)
    if ($batch.Invoke($null, $args) -ne $count -or [Math]::Abs($args[0] - $remaining) -gt 0.00001) {
        throw "Unexpected food batch for carry=$carry, rate=$rate, dt=$dt, unit mass=$mass."
    }
}

Check-Batch 0.0 0.5 0.2 1.0 0 0.1
Check-Batch 0.9 1.0 0.2 1.0 1 0.1
Check-Batch 0.75 2.0 0.25 0.25 2 0.75
Check-Batch 0.75 100000 60 1.0 20 0.75
Check-Batch 0.25 ([float]::NaN) 0.2 1.0 0 0.25
Check-Batch 0.25 1.0 0.2 0.0 0 0.25
'PASS: food prefab identities and native 293 K baseline, scoped emission path, pressure, recipe inputs, units and bounded batches.'
