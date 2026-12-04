param(
    [Parameter(Mandatory=$true)][string]$GameManaged,
    [Parameter(Mandatory=$true)][string]$CecilPath,
    [Parameter(Mandatory=$true)][string]$PatchRoot,
    [Parameter(Mandatory=$true)][string]$DefaultsDirectory
)
$ErrorActionPreference='Stop'
if ($PSVersionTable.PSEdition -ne 'Core') { throw 'Use PowerShell 7 (pwsh): the current game assemblies require a runtime supporting default interface methods.' }
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$fixture=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot ('test-results\upstream-'+[Guid]::NewGuid().ToString('N'))))
$testBoundary=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'test-results'))+[IO.Path]::DirectorySeparatorChar
if (!$fixture.StartsWith($testBoundary,[StringComparison]::OrdinalIgnoreCase)) { throw 'Fixture must be isolated beneath patch/test-results.' }
New-Item -ItemType Directory -Path $fixture | Out-Null
$json=Join-Path $fixture 'Newtonsoft.Json.dll'
Copy-Item -LiteralPath (Join-Path $GameManaged 'Newtonsoft.Json.dll') -Destination $json
Copy-Item -LiteralPath $DefaultsDirectory -Destination (Join-Path $fixture 'defaults') -Recurse
$helper=Join-Path $fixture 'CustomizeGeyserPortable.dll'
& $compiler /nologo /target:library "/out:$helper" "/reference:$json" (Join-Path $PSScriptRoot 'WorkshopBootstrap.cs') (Join-Path $PSScriptRoot 'WorkshopEntry.cs') (Join-Path $PSScriptRoot 'tests\WorkshopGameFixture.cs')
if($LASTEXITCODE -ne 0) {throw 'Isolated helper compilation failed.'}
Add-Type -Path $CecilPath
$resolver=[Mono.Cecil.DefaultAssemblyResolver]::new()
$resolver.AddSearchDirectory([IO.Path]::GetFullPath($GameManaged))
$resolver.AddSearchDirectory([IO.Path]::GetFullPath($PatchRoot))
$resolver.AddSearchDirectory($fixture)
$resolver.AddSearchDirectory((Split-Path -Parent $compiler))
$parameters=[Mono.Cecil.ReaderParameters]::new();$parameters.AssemblyResolver=$resolver
$a=[Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $PatchRoot 'CustomizeGeyser.dll'),$parameters)
$h=[Mono.Cecil.AssemblyDefinition]::ReadAssembly($helper)
$settings=$a.MainModule.Types | Where-Object FullName -eq 'Shared.BaseSettings`1'
$state=$a.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.CustomizeGeyserState'
$load=$settings.Methods | Where-Object Name -eq 'TryLoad'
$loadBefore=($load.Body.Instructions | ForEach-Object ToString) -join "`n"
$gameRoot=Join-Path $fixture 'game-root'
$op=[Mono.Cecil.Cil.OpCodes]
# Replace every exact Util.RootFolder call in this TEST COPY before it can load.
$replaced=0
foreach($type in $a.MainModule.Types) {
 foreach($method in $type.Methods | Where-Object HasBody) {
  foreach($instruction in $method.Body.Instructions) {
   if($instruction.Operand -and $instruction.Operand.FullName -eq 'System.String Util::RootFolder()') {
    $instruction.OpCode=$op::Ldstr;$instruction.Operand=$gameRoot;$replaced++
   }
  }
 }
}
if($replaced -lt 2) {throw 'Expected config default path and injected bootstrap root replacements.'}
$cctor=$settings.Methods | Where-Object Name -eq '.cctor'
if($cctor.Body.Instructions[0].OpCode.Code -ne [Mono.Cecil.Cil.Code]::Ldstr -or $cctor.Body.Instructions[0].Operand -ne $gameRoot) {throw 'Unsafe fixture bootstrap root.'}
$pathMethod=$state.Methods | Where-Object Name -eq 'get_DefaultPath'
if($pathMethod.Body.Instructions[0].OpCode.Code -ne [Mono.Cecil.Cil.Code]::Ldstr -or $pathMethod.Body.Instructions[0].Operand -ne $gameRoot) {throw 'Unsafe fixture settings path.'}
# UI formatting/hash services are the only constructor-native seams. The
# actual state constructor, fields, generic TryLoad and JsonTool are preserved.
$seams=$h.MainModule.Types | Where-Object FullName -eq 'WorkshopTestSeams'
foreach($type in @($state,($a.MainModule.Types | Where-Object FullName -eq 'CustomizeGeyser.GeoTunerStruct'))) {
 foreach($ctor in $type.Methods | Where-Object Name -eq '.ctor') {
  foreach($instruction in $ctor.Body.Instructions) {
   if($instruction.Operand -and $instruction.Operand.FullName -in @('System.String STRINGS/UI::FormatAsLink(System.String,System.String)','System.String STRINGS.UI::FormatAsLink(System.String,System.String)')) {
    $instruction.Operand=$a.MainModule.ImportReference(($seams.Methods | Where-Object Name -eq 'FormatAsLink'))
   }
   if($instruction.Operand -and $instruction.Operand.FullName -eq 'System.Int32 Hash::SDBMLower(System.String)') {
    $instruction.Operand=$a.MainModule.ImportReference(($seams.Methods | Where-Object Name -eq 'StringHash'))
   }
  }
 }
}
# Any typed deserialize error or version-driven rewrite now fails the test,
# rather than opening a game dialog or silently serializing away unknown data.
$exceptionType=[Mono.Cecil.TypeReference]::new('System','InvalidOperationException',$a.MainModule,$a.MainModule.TypeSystem.CoreLibrary)
$exceptionCtor=[Mono.Cecil.MethodReference]::new('.ctor',$a.MainModule.TypeSystem.Void,$exceptionType)
$exceptionCtor.HasThis=$true
$exceptionCtor.Parameters.Add([Mono.Cecil.ParameterDefinition]::new($a.MainModule.TypeSystem.String))
foreach($method in @(($settings.Methods | Where-Object Name -eq 'TrySave'),($state.Methods | Where-Object Name -eq 'OnError'))) {
 $method.Body.Instructions.Clear();$method.Body.Variables.Clear();$method.Body.ExceptionHandlers.Clear()
 $il=$method.Body.GetILProcessor();$il.Emit($op::Ldstr,('Unexpected upstream '+$method.Name));$il.Emit($op::Newobj,$exceptionCtor);$il.Emit($op::Throw)
}
if((($load.Body.Instructions | ForEach-Object ToString) -join "`n") -ne $loadBefore) {throw 'The actual upstream TryLoad implementation was modified.'}
$copy=Join-Path $fixture 'CustomizeGeyser.dll'
$a.Write($copy);$a.Dispose();$h.Dispose()
$runner=Join-Path $fixture 'WorkshopUpstreamTests.exe'
& $compiler /nologo /target:exe "/out:$runner" "/reference:$json" "/reference:$helper" (Join-Path $PSScriptRoot 'tests\WorkshopUpstreamTests.cs')
if($LASTEXITCODE -ne 0) {throw 'Actual-upstream runner compilation failed.'}
$runnerAssembly=[Reflection.Assembly]::LoadFrom($runner)
$stdout=[IO.StringWriter]::new()
$previousOut=[Console]::Out
try {
 [Console]::SetOut($stdout)
 $arguments=[object[]]::new(1)
 $arguments[0]=[string[]]@($fixture,[IO.Path]::GetFullPath($GameManaged))
 $result=$runnerAssembly.EntryPoint.Invoke($null,$arguments)
} finally { [Console]::SetOut($previousOut) }
$results=$stdout.ToString()
if($result -ne 0) {throw 'Actual-upstream fixture failed.'}
$results | Set-Content -LiteralPath (Join-Path $fixture 'results.txt') -Encoding UTF8
$results
Write-Output "Isolated upstream evidence: $fixture"
