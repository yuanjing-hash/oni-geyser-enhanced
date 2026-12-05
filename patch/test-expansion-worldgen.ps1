param(
    [Parameter(Mandatory = $true)][string]$GameManaged,
    [Parameter(Mandatory = $true)][string]$CecilPath,
    [Parameter(Mandatory = $true)][string]$PatchRoot
)
$ErrorActionPreference = 'Stop'
Add-Type -LiteralPath (Resolve-Path -LiteralPath $CecilPath).Path

function Require-Call($method, [string]$callee) {
    if (!($method.Body.Instructions | Where-Object {
        $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.FullName.EndsWith($callee, [StringComparison]::Ordinal)
    } | Select-Object -First 1)) { throw "Missing $callee in $($method.FullName)" }
}

$helperPath = (Resolve-Path -LiteralPath (Join-Path $PatchRoot 'CustomizeGeyserPortable.dll')).Path
$gamePath = Join-Path $GameManaged 'Assembly-CSharp.dll'
$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($gamePath)
$image = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($helperPath)
try {
    $hook = $image.MainModule.GetType('CustomizeGeyserPortable.ExpansionWorldgen')
    $method = $hook.Methods | Where-Object Name -eq 'AfterGenerateWorldMobs'
    Require-Call $method 'ExpansionWorldgen::get_ReservoirsEnabled()'
    Require-Call $method 'ReservoirVariants::SelectGeneratedVariant(System.String,System.Int32,System.Int32,System.Int32)'
    Require-Call $method 'TemplateClasses.Prefab::set_id(System.String)'
    $native = $game.MainModule.GetType('ProcGenGame.WorldGen').Methods | Where-Object Name -eq 'SpawnMobsAndTemplates'
    Require-Call $native 'ProcGenGame.GameSpawnData::AddRange(System.Collections.Generic.IEnumerable`1<System.Collections.Generic.KeyValuePair`2<System.Int32,System.String>>)'
    $prefix = $hook.Methods | Where-Object Name -eq 'BeforeInitializeWeights'
    Require-Call $prefix 'ExpansionWorldgen::get_FoodEnabled()'
}
finally {
    $image.Dispose()
    $game.Dispose()
}

foreach ($file in '0Harmony.dll','UnityEngine.CoreModule.dll','Assembly-CSharp-firstpass.dll','Assembly-CSharp.dll') {
    [Reflection.Assembly]::LoadFrom((Join-Path $GameManaged $file)) | Out-Null
}
$assembly = [Reflection.Assembly]::LoadFrom($helperPath)
$override = $assembly.GetType('CustomizeGeyserPortable.ExpansionWorldgen+WeightOverride', $true)
$binding = [Reflection.BindingFlags]'Instance,NonPublic'
$table = [Collections.Generic.Dictionary[string,int]]::new()
$table['steam'] = 7
$table['sleet_wheat_geyser'] = 4
$table['pincha_pepper_geyser'] = 0
$table['liquid_oxygen_spring'] = 3
$scope = $override.GetConstructors($binding)[0].Invoke([object[]]@($table))
if ($table['sleet_wheat_geyser'] -ne 0 -or $table['pincha_pepper_geyser'] -ne 0 -or $table['mushroom_geyser'] -ne 0 -or
    $table['steam'] -ne 7 -or $table['liquid_oxygen_spring'] -ne 3) { throw 'Food scope changed unrelated map weights.' }
$override.GetMethod('Restore', $binding).Invoke($scope, $null) | Out-Null
if ($table['sleet_wheat_geyser'] -ne 4 -or $table['pincha_pepper_geyser'] -ne 0 -or $table.ContainsKey('mushroom_geyser') -or
    $table['steam'] -ne 7 -or $table['liquid_oxygen_spring'] -ne 3) { throw 'Map option did not restore the original user weights.' }
Write-Output 'PASS: independent food weights and world-generation-only reservoir placement against native assemblies.'
