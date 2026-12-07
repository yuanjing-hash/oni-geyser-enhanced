param(
    [string]$SourceMod,
    [Parameter(Mandatory = $true)][string]$GameManaged,
    [Parameter(Mandatory = $true)][string]$CecilPath,
    [switch]$Workshop,
    [string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
if (!$SourceMod) {
    $SourceMod = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Klei\OxygenNotIncluded\mods\Steam\1861107947\CustomizeGeyser.dll'
}
foreach ($required in @($SourceMod, $CecilPath, (Join-Path $GameManaged 'Assembly-CSharp.dll'), (Join-Path $GameManaged '0Harmony.dll'), (Join-Path $GameManaged 'UnityEngine.CoreModule.dll'))) {
    if (!(Test-Path -LiteralPath $required -PathType Leaf)) { throw "Required build input not found: $required" }
}
$expected = '6E8F5B81A9878668FECC86883B17BBD6502C456B07CEBE3E5E3A419116C4E5BB'
if ((Get-FileHash -LiteralPath $SourceMod -Algorithm SHA256).Hash -ne $expected) {
    throw 'The source CustomizeGeyser DLL differs from the reviewed 1.0.36 build.'
}

$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$outputRoot = $PSScriptRoot
if ($OutputDirectory) {
    $outputRoot = [IO.Path]::GetFullPath($OutputDirectory)
    if (Test-Path -LiteralPath $outputRoot) { throw 'OutputDirectory must be fresh; existing builds are preserved.' }
    New-Item -ItemType Directory -Path $outputRoot | Out-Null
} elseif ($Workshop) {
    throw 'Workshop builds require a fresh -OutputDirectory; the installed/manual binaries must not be overwritten.'
}
$helperPath = Join-Path $outputRoot 'CustomizeGeyserPortable.dll'
$compileReferences = @("/reference:$(Join-Path $GameManaged '0Harmony.dll')", "/reference:$(Join-Path $GameManaged 'UnityEngine.CoreModule.dll')")
$compileOptions = @()
$compileSources = @((Join-Path $PSScriptRoot 'MorphLabels.cs'), (Join-Path $PSScriptRoot 'ModManagerCompatibility.cs'))
if ($Workshop) {
    $compileReferences += @("/reference:$(Join-Path $GameManaged 'Assembly-CSharp.dll')", "/reference:$(Join-Path $GameManaged 'Assembly-CSharp-firstpass.dll')", "/reference:$(Join-Path $GameManaged 'Newtonsoft.Json.dll')",
        "/reference:$(Join-Path $GameManaged 'UnityEngine.UI.dll')")
    $compileOptions += '/define:WORKSHOP'
    $configRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'config'
    foreach ($resource in 'geyser-names-en.tsv','geyser-descriptions-en.tsv','CustomizeGeyser.json','expansion-geysers.json') {
        $compileOptions += "/resource:$(Join-Path $configRoot $resource),CustomizeGeyser.$resource"
    }
    $compileSources += @((Join-Path $PSScriptRoot 'WorkshopBootstrap.cs'), (Join-Path $PSScriptRoot 'WorkshopEntry.cs'), (Join-Path $PSScriptRoot 'GeyserDormancySchedule.cs'),
        (Join-Path $PSScriptRoot 'OilReservoirMorph.cs'), (Join-Path $PSScriptRoot 'FoodGeyserRuntime.cs'), (Join-Path $PSScriptRoot 'NativeFeatureMorph.cs'),
        (Join-Path $PSScriptRoot 'ReservoirVariants.cs'), (Join-Path $PSScriptRoot 'ExpansionWorldgen.cs'), (Join-Path $PSScriptRoot 'WorkshopLocalization.cs'))
}
if (Test-Path -LiteralPath (Join-Path $GameManaged 'netstandard.dll')) {
    $compileReferences += "/reference:$(Join-Path $GameManaged 'netstandard.dll')"
}
& $compiler /nologo /target:library /optimize+ "/out:$helperPath" @compileOptions @compileReferences @compileSources
if ($LASTEXITCODE -ne 0) { throw 'Failed to build the label helper.' }

Add-Type -Path $CecilPath
$resolver = [Mono.Cecil.DefaultAssemblyResolver]::new()
$resolver.AddSearchDirectory($GameManaged)
$resolver.AddSearchDirectory((Split-Path -Parent $SourceMod))
$resolver.AddSearchDirectory($PSScriptRoot)
$resolver.AddSearchDirectory((Split-Path -Parent $compiler))
$parameters = [Mono.Cecil.ReaderParameters]::new()
$parameters.AssemblyResolver = $resolver
$original = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($SourceMod, $parameters)
$module = $original.MainModule
$helper = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($helperPath)
$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $GameManaged 'Assembly-CSharp.dll'))
$labels = $helper.MainModule.Types | Where-Object Name -eq 'MorphLabels'
$format = $module.ImportReference(($labels.Methods | Where-Object Name -eq 'Format'))
$normalize = $module.ImportReference(($labels.Methods | Where-Object Name -eq 'Normalize'))
$audit = $module.ImportReference(($labels.Methods | Where-Object Name -eq 'Audit'))
$morph = $module.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserMorph'
$next = $morph.Methods | Where-Object Name -eq 'NextGeyser'
$update = $morph.Methods | Where-Object Name -eq 'UpdateButton'
$spawn = $morph.Methods | Where-Object Name -eq 'OnSpawn'
$index = $morph.Fields | Where-Object Name -eq '_CurrentGeyserIndex'
$selection = $morph.Fields | Where-Object Name -eq '_CurrentGeyserSelectionTag'
$button = $morph.Fields | Where-Object Name -eq '_ButtonText'
$getTypes = ($next.Body.Instructions | Where-Object { $_.Operand.Name -eq 'get_GeyserTypes' } | Select-Object -First 1).Operand
$getCount = ($next.Body.Instructions | Where-Object { $_.Operand.Name -eq 'get_Count' } | Select-Object -First 1).Operand
$getItem = ($next.Body.Instructions | Where-Object { $_.Operand.Name -eq 'get_Item' } | Select-Object -First 1).Operand
$typeId = ($next.Body.Instructions | Where-Object { $_.Operand.Name -eq 'id' } | Select-Object -First 1).Operand
$properName = ($update.Body.Instructions | Where-Object { $_.Operand.Name -eq 'ProperName' } | Select-Object -First 1).Operand
$getObject = ($spawn.Body.Instructions | Where-Object { $_.Operand.Name -eq 'get_gameObject' } | Select-Object -First 1).Operand

# The displayed target uses the same registry entry that OnCompleteWork morphs into.
$update.Body.Instructions.Clear()
$update.Body.Variables.Clear()
$update.Body.ExceptionHandlers.Clear()
$il = $update.Body.GetILProcessor()
$op = [Mono.Cecil.Cil.OpCodes]
$il.Emit($op::Ldarg_0)
$il.Emit($op::Call, $getTypes)
$il.Emit($op::Ldarg_0)
$il.Emit($op::Ldfld, $index)
$il.Emit($op::Callvirt, $getItem)
$il.Emit($op::Ldfld, $typeId)
$il.Emit($op::Ldarg_0)
$il.Emit($op::Ldfld, $selection)
$il.Emit($op::Call, $properName)
$il.Emit($op::Ldarg_0)
$il.Emit($op::Ldfld, $index)
$il.Emit($op::Call, $getTypes)
$il.Emit($op::Callvirt, $getCount)
$il.Emit($op::Call, $format)
$il.Emit($op::Stfld, $button)
$il.Emit($op::Ret)

# A saved tag is geyser_ID, while the registry stores ID. Restore its actual index.
$selectionAssignment = $spawn.Body.Instructions | Where-Object {
    $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Stfld -and $_.Operand.Name -eq 'selection' -and $_.Previous.Operand.Name -eq 'get_Name'
} | Select-Object -First 1
if (!$selectionAssignment) { throw 'Expected saved-selection assignment was not found.' }
$spawn.Body.GetILProcessor().InsertBefore($selectionAssignment, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $normalize))
$spawnReturn = $spawn.Body.Instructions[$spawn.Body.Instructions.Count - 1]
$spawn.Body.GetILProcessor().InsertBefore($spawnReturn, [Mono.Cecil.Cil.Instruction]::Create($op::Ldarg_0))
$spawn.Body.GetILProcessor().InsertBefore($spawnReturn, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $audit))

# Refresh the existing target button as part of the same click.
$gameType = $game.MainModule.Types | Where-Object FullName -eq 'Game'
$menuType = $game.MainModule.Types | Where-Object FullName -eq 'UserMenu'
$instance = $module.ImportReference(($gameType.Methods | Where-Object Name -eq 'get_Instance'))
$menu = $module.ImportReference(($gameType.Fields | Where-Object Name -eq 'userMenu'))
$refresh = $module.ImportReference(($menuType.Methods | Where-Object { $_.Name -eq 'Refresh' -and $_.Parameters.Count -eq 1 }))
$ret = $next.Body.Instructions[$next.Body.Instructions.Count - 1]
$il = $next.Body.GetILProcessor()
$il.InsertBefore($ret, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $instance))
$il.InsertBefore($ret, [Mono.Cecil.Cil.Instruction]::Create($op::Ldfld, $menu))
$il.InsertBefore($ret, [Mono.Cecil.Cil.Instruction]::Create($op::Ldarg_0))
$il.InsertBefore($ret, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $getObject))
$il.InsertBefore($ret, [Mono.Cecil.Cil.Instruction]::Create($op::Callvirt, $refresh))

# Reuse the existing entry point; install optional compatibility after all DLLs
# are available. The base hook is preserved even if a later game adds behavior.
$entry = $module.Types | Where-Object FullName -eq 'CustomizeGeyser.FumiKMod'
$userMod = $game.MainModule.Types | Where-Object FullName -eq 'KMod.UserMod2'
$baseHook = $userMod.Methods | Where-Object { $_.Name -eq 'OnAllModsLoaded' -and $_.Parameters.Count -eq 2 }
if (!$baseHook -or !$baseHook.IsVirtual -or ($entry.Methods | Where-Object Name -eq 'OnAllModsLoaded')) {
    throw 'The reviewed OnAllModsLoaded entry shape changed.'
}
$attributes = [Mono.Cecil.MethodAttributes]::Public -bor [Mono.Cecil.MethodAttributes]::Virtual -bor [Mono.Cecil.MethodAttributes]::HideBySig
$hook = [Mono.Cecil.MethodDefinition]::new('OnAllModsLoaded', $attributes, $module.TypeSystem.Void)
foreach ($parameter in $baseHook.Parameters) {
    $hook.Parameters.Add([Mono.Cecil.ParameterDefinition]::new($parameter.Name, $parameter.Attributes, $module.ImportReference($parameter.ParameterType)))
}
$entry.Methods.Add($hook)
$compat = $helper.MainModule.Types | Where-Object Name -eq 'ModManagerCompatibility'
$install = $module.ImportReference(($compat.Methods | Where-Object Name -eq 'Install'))
$il = $hook.Body.GetILProcessor()
$il.Emit($op::Ldarg_0)
$il.Emit($op::Ldarg_1)
$il.Emit($op::Ldarg_2)
$il.Emit($op::Call, $module.ImportReference($baseHook))
$il.Emit($op::Ldarg_1)
$il.Emit($op::Call, $install)
if ($Workshop) {
    foreach ($extension in 'GeyserDormancySchedule','OilReservoirMorph','FoodGeyserRuntime','NativeFeatureMorph','ReservoirVariants','ExpansionWorldgen') {
        $type = $helper.MainModule.Types | Where-Object FullName -eq "CustomizeGeyserPortable.$extension"
        $method = $type.Methods | Where-Object Name -eq 'Install'
        if (!$method -or $method.Parameters.Count -ne 1 -or $method.Parameters[0].ParameterType.FullName -ne 'HarmonyLib.Harmony') {
            throw "Missing Harmony entry for $extension."
        }
        $il.Emit($op::Ldarg_1)
        $il.Emit($op::Call, $module.ImportReference($method))
    }
}
$il.Emit($op::Ret)

if ($Workshop) {
    $generator = ($module.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserGenericConfig_GenerateConfigs').Methods |
        Where-Object Name -eq 'Postfix'
    $nameAndDescription = @($generator.Body.Instructions | Where-Object {
        $_.Operand.FullName -eq 'System.Void Strings::Add(System.String[])'
    })
    if ($nameAndDescription.Count -ne 2) { throw 'The upstream geyser species string registrations changed.' }
    $localization = $helper.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyserPortable.WorkshopLocalization'
    $addLocalizedStrings = $module.ImportReference(($localization.Methods | Where-Object Name -eq 'AddLocalizedGeyserStrings'))
    foreach ($instruction in $nameAndDescription) { $instruction.Operand = $addLocalizedStrings }

    # BaseSettings<T> is beforefieldinit. OnLoad alone is too late on runtimes
    # that eagerly initialize its singleton while JIT-compiling the entry.
    $settings = $module.Types | Where-Object FullName -eq 'Shared.BaseSettings`1'
    $cctor = $settings.Methods | Where-Object Name -eq '.cctor'
    if (!$cctor -or @($cctor.Body.Instructions | Where-Object { $_.Operand.Name -eq 'TryLoad' }).Count -ne 1) {
        throw 'The original settings singleton initializer no longer matches the reviewed shape.'
    }
    $state = $module.Types | Where-Object FullName -eq 'CustomizeGeyser.CustomizeGeyserState'
    $options = ($state.Properties | Where-Object Name -eq 'RandomizerEnabled').CustomAttributes |
        Where-Object { $_.AttributeType.FullName -eq 'PeterHan.PLib.Options.OptionAttribute' }
    if (!$options -or $options.ConstructorArguments.Count -ne 4) {
        throw 'The upstream Mod Manager options contract changed.'
    }
    foreach ($name in 'GenerateFoodGeysers','GenerateResourceReservoirs') {
        if ($state.Properties | Where-Object Name -eq $name) { throw "Option already exists: $name" }
        $type = $module.TypeSystem.Boolean
        $field = [Mono.Cecil.FieldDefinition]::new("<$name>k__BackingField", [Mono.Cecil.FieldAttributes]::Private, $type)
        $state.Fields.Add($field)
        $attributes = [Mono.Cecil.MethodAttributes]::Public -bor [Mono.Cecil.MethodAttributes]::HideBySig -bor [Mono.Cecil.MethodAttributes]::SpecialName
        $getter = [Mono.Cecil.MethodDefinition]::new("get_$name", $attributes, $type)
        $setter = [Mono.Cecil.MethodDefinition]::new("set_$name", $attributes, $module.TypeSystem.Void)
        $setter.Parameters.Add([Mono.Cecil.ParameterDefinition]::new('value', [Mono.Cecil.ParameterAttributes]::None, $type))
        $state.Methods.Add($getter)
        $state.Methods.Add($setter)
        $reader = $getter.Body.GetILProcessor()
        $reader.Emit($op::Ldarg_0)
        $reader.Emit($op::Ldfld, $field)
        $reader.Emit($op::Ret)
        $writer = $setter.Body.GetILProcessor()
        $writer.Emit($op::Ldarg_0)
        $writer.Emit($op::Ldarg_1)
        $writer.Emit($op::Stfld, $field)
        $writer.Emit($op::Ret)
        $property = [Mono.Cecil.PropertyDefinition]::new($name, [Mono.Cecil.PropertyAttributes]::None, $type)
        $property.GetMethod = $getter
        $property.SetMethod = $setter
        $option = [Mono.Cecil.CustomAttribute]::new($options.Constructor)
        $option.ConstructorArguments.Add([Mono.Cecil.CustomAttributeArgument]::new($module.TypeSystem.String, "CustomizeGeyser.LOCSTRINGS.${name}_Title"))
        $option.ConstructorArguments.Add([Mono.Cecil.CustomAttributeArgument]::new($module.TypeSystem.String, "CustomizeGeyser.LOCSTRINGS.${name}_ToolTip"))
        $option.ConstructorArguments.Add($options.ConstructorArguments[2])
        $option.ConstructorArguments.Add($options.ConstructorArguments[3])
        $property.CustomAttributes.Add($option)
        $state.Properties.Add($property)
    }
    $defaultPath = $state.Methods | Where-Object Name -eq 'get_DefaultPath'
    $rootFolder = @($defaultPath.Body.Instructions | Where-Object { $_.Operand.Name -eq 'RootFolder' })
    if ($rootFolder.Count -ne 1) { throw 'The original configuration root-folder API changed.' }
    $bootstrap = $helper.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyserPortable.WorkshopEntry'
    $ensure = $module.ImportReference(($bootstrap.Methods | Where-Object Name -eq 'Ensure'))
    $first = $cctor.Body.Instructions[0]
    $cctor.Body.GetILProcessor().InsertBefore($first, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $rootFolder[0].Operand))
    $cctor.Body.GetILProcessor().InsertBefore($first, [Mono.Cecil.Cil.Instruction]::Create($op::Call, $ensure))
}

$outputPath = Join-Path $outputRoot 'CustomizeGeyser.dll'
$original.Write($outputPath)
$original.Dispose()
$helper.Dispose()
$game.Dispose()

$patched = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($outputPath)
$patchedType = $patched.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.GeyserMorph'
$report = foreach ($name in @('OnSpawn', 'NextGeyser', 'UpdateButton')) {
    $method = $patchedType.Methods | Where-Object Name -eq $name
    "METHOD $($method.FullName)"
    $method.Body.Instructions | ForEach-Object ToString
}
$entryHook = ($patched.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.FumiKMod').Methods | Where-Object Name -eq 'OnAllModsLoaded'
$report += "METHOD $($entryHook.FullName)"
$report += $entryHook.Body.Instructions | ForEach-Object ToString
if ($Workshop) {
    $settingsHook = ($patched.MainModule.Types | Where-Object FullName -eq 'Shared.BaseSettings`1').Methods | Where-Object Name -eq '.cctor'
    $report += "METHOD $($settingsHook.FullName)"
    $report += $settingsHook.Body.Instructions | ForEach-Object ToString
}
$report | Set-Content -LiteralPath (Join-Path $outputRoot 'patched-methods.txt') -Encoding utf8
$patched.Dispose()
Get-FileHash -LiteralPath $outputPath, $helperPath -Algorithm SHA256 | Format-Table -AutoSize
if ($Workshop) {
    & (Join-Path $PSScriptRoot 'verify-workshop.ps1') -CecilPath $CecilPath -PatchRoot $outputRoot
    if ($LASTEXITCODE -ne 0) { throw 'Workshop binary verification failed.' }
}
