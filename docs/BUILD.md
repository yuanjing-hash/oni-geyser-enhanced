# Reproducible build

Run commands from the repository root. Use a short workspace path on Windows, for example `D:\Mods\Geysers`, because nested asset paths may exceed the legacy Windows path limit in a deeply nested temporary folder.

## Inputs

- Python 3.11 or later is recommended. The payload builder itself uses only the standard library.
- PowerShell 7, the Windows .NET Framework C# compiler, and a compatible installed game's managed assemblies.
- The exact original Customize Geyser 1.0.36.0 DLL with SHA-256 `6E8F5B81A9878668FECC86883B17BBD6502C456B07CEBE3E5E3A419116C4E5BB`.
- Mono.Cecil passed by path. It is a build dependency, not a gameplay payload file.
- Original raster sheets and their authoring provenance under `original-art/`. Follow that directory's pipeline documentation for image dependencies, motion compilation and rendering.

The game, Harmony, Mono.Cecil, Mod Manager and old More Geysers assets must not be copied into this repository as ad hoc build dependencies.

## Build and verify the patch

Replace these example paths with installed locations:

```powershell
pwsh ./patch/build-patch.ps1 -GameManaged 'D:\Games\OxygenNotIncluded\OxygenNotIncluded_Data\Managed' -CecilPath 'D:\BuildTools\Mono.Cecil.dll'
pwsh ./patch/verify-patch.ps1 -CecilPath 'D:\BuildTools\Mono.Cecil.dll'
pwsh ./patch/test-compatibility.ps1 -GameManaged 'D:\Games\OxygenNotIncluded\OxygenNotIncluded_Data\Managed'
```

If Steam has updated the source mod, pass `-SourceMod` with an independently retained, hash-matching original copy. The build intentionally rejects an unreviewed upstream binary. See [patch details](../patch/README.md).

## Compile original resources

The authoring manifest is `original-art/manifest.json`. It contains 25 sets, each with a stable geyser `id`, `asset_name`, `_kanim` reference, geometry and source-sheet path. The geometry must match the canonical configuration.

The pipeline must produce all of the following before the payload builder will accept it:

- `original-art/build/runtime/anim/assets/<asset_name>/<asset_name>.png`
- `original-art/build/runtime/anim/assets/<asset_name>/<asset_name>_build.bytes`
- `original-art/build/runtime/anim/assets/<asset_name>/<asset_name>_anim.bytes`
- `original-art/build/validation.json` with schema 1, passed status, source hashes, full manifest-entry hashes, authoring-code hashes, provenance hashes, resource hashes, clips and symbols for every set.

Every set needs `inactive`, `shake`, `erupt`, `tracker` and `geotracker_target`. Diagnostic/placeholder output is rejected. Missing sources, missing validation, changed source bytes, changed motion/anchor specifications, changed authoring code and changed compiled bytes are all hard failures. Use the exact conversion and preview commands in the animation pipeline's README.

The builder imports the pipeline's standard-library-only `original-art/provenance.py` verifier and rechecks each selected source chain. Its reviewed entry must match the final PNG hash, a nonempty initial `prompt_file`, and any ordered accepted `prompt_files`. A refinement chain also retains `parent_source` and its SHA-256. Paths stay under `original-art/`. The validation record must have `provenance_verified: true` and a matching `provenance_sha256`; changing an accepted prompt or provenance entry after validation requires validation again, while missing or changed unreviewed parent bytes fail outright. Legacy entries with only `prompt_file` remain supported.

Alternate authoring manifests require an isolated `--work-dir` under `original-art/build/`. For example, the V2 prototypes use `--manifest revisions/v2/manifest.json --work-dir build/prototypes/v2`. The payload builder reads only the canonical manifest, canonical complete validation report and the exact 75 listed runtime resource files. Prototype output, source revisions, native-reference comparisons and previews are never copied into the payload. Promoting an accepted revision means updating canonical source paths, prompts, provenance and manifest, then rebuilding and validating all 25 sets; a partial prototype report cannot be substituted.

## Assemble a payload

```powershell
python -m unittest discover -s docs/tests -v
python -m py_compile build_payload.py
powershell -NoProfile -ExecutionPolicy Bypass -File ./docs/tests/test_install_upgrade.ps1
python ./build_payload.py --output ./build/release-1.0.36.3/payload
```

The output path must not exist. Choose a new path for each build; this prevents a successful rebuild from retaining old third-party animation files. Failed preflight leaves the output untouched. An I/O failure during copying may leave an incomplete new directory; it must not be distributed without a successful build manifest.

Version 1.0.36.3 is the V2 art candidate. Its runtime acceptance starts as pending even though V1 version 1.0.36.2 previously loaded in the game. Do not copy the prior version's partial acceptance status into this candidate.

`config/CustomizeGeyser.json` already contains the requested 1.2x output and 0.8x active/dormant season values. The build only changes animation references. It never rescales those values, changes save IDs, or reads a local backup directory.

The report `payload/build-manifest.json` records all payload file hashes, original-sheet and generation-chain hashes, type counts, version and declared runtime acceptance status. A successful report proves packaging consistency, not live gameplay.

By default the installer regression uses an isolated synthetic payload to verify base-game and DLC upgrade activation, title/identity, exact configuration/activation rollback, unrelated mod preservation and retention of newer saves. Passing `-PackageRoot` selects a staged real package as read-only input, verifies its manifest and every installed file hash, and runs the same install/restore checks in synthetic colonies under `build/tests/`. Neither mode installs into the real game directory or establishes actual-game acceptance.

## Prepare the portable directory

Use a new staging directory containing the freshly built `payload` folder. Copy the tracked `Install.cmd`, `Install.ps1`, `Restore.ps1` and user-facing text/TSV files from `package/` into that staging directory. Do not copy the existing ignored `package/payload/`, which may contain a previous personal migration build.

Include the original-art source and build documentation in a separate source archive or clearly separated source directory. The runtime payload needs compiled resources only. Keep the original ZIP and backups intact.

Before creating the final archive, run the alternate-Documents install/restore fixture and the live checks in [VALIDATION.md](VALIDATION.md), update the acceptance record, and generate a SHA-256 list for the exact staged files. Never put colony saves, player logs, credentials, download caches or personal backup manifests in a public artifact.

### Stage the V2 candidate

After canonical promotion and the complete animation build, the following PowerShell commands validate the current resources, build a fresh payload, and stage an explicitly pending candidate ZIP. Run this instead of the standalone payload command above. This prepares a local candidate for isolated installation and actual-game acceptance; it does not publish or mark those checks passed. Update the staged acceptance documents and regenerate hashes/ZIP after any later acceptance-record changes.

```powershell
$ErrorActionPreference = 'Stop'
$repo = (Get-Location).Path
$release = Get-Content -LiteralPath (Join-Path $repo 'config/release.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$releaseRoot = Join-Path $repo ('build/release-' + $release.version)
$payloadRoot = Join-Path $releaseRoot 'payload'
$stage = Join-Path $releaseRoot 'portable'
$candidateZip = Join-Path $releaseRoot ('CustomizeGeyser-' + $release.version + '-portable-candidate.zip')
if ((Test-Path -LiteralPath $payloadRoot) -or (Test-Path -LiteralPath $stage) -or (Test-Path -LiteralPath $candidateZip)) {
    throw 'Candidate staging already exists. Preserve it and choose a new releaseRoot before retrying.'
}

python -m unittest discover -s docs/tests -v
if ($LASTEXITCODE -ne 0) { throw 'Packaging regressions failed.' }
python ./original-art/build_animations.py validate --require-complete
if ($LASTEXITCODE -ne 0) { throw 'Canonical animation validation failed.' }
python ./build_payload.py --output $payloadRoot
if ($LASTEXITCODE -ne 0) { throw 'Payload build failed.' }

New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -LiteralPath $payloadRoot -Destination $stage -Recurse
foreach ($name in @('Install.cmd', 'Install.ps1', 'Restore.ps1', '使用说明.txt', '配置参数说明.txt', '泉类型对照表.tsv')) {
    Copy-Item -LiteralPath (Join-Path $repo ('package/' + $name)) -Destination (Join-Path $stage $name)
}
$stageDocs = Join-Path $stage 'docs'
New-Item -ItemType Directory -Path $stageDocs | Out-Null
foreach ($name in @('VALIDATION.md', 'RELEASE-1.0.36.3.md', 'RELEASE-1.0.36.2.md', 'WORKSHOP.md')) {
    Copy-Item -LiteralPath (Join-Path $repo ('docs/' + $name)) -Destination (Join-Path $stageDocs $name)
}
powershell -NoProfile -ExecutionPolicy Bypass -File ./docs/tests/test_install_upgrade.ps1 -PackageRoot $stage
if ($LASTEXITCODE -ne 0) { throw 'Exact-package install/restore failed in Windows PowerShell 5.1.' }
pwsh -NoProfile -File ./docs/tests/test_install_upgrade.ps1 -PackageRoot $stage
if ($LASTEXITCODE -ne 0) { throw 'Exact-package install/restore failed in PowerShell 7.' }
$sums = @(Get-ChildItem -LiteralPath $stage -Recurse -File | Sort-Object FullName | ForEach-Object {
    $relative = $_.FullName.Substring($stage.Length + 1).Replace('\', '/')
    ((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() + '  ' + $relative)
})
$sums | Set-Content -LiteralPath (Join-Path $stage 'SHA256SUMS.txt') -Encoding UTF8
Compress-Archive -LiteralPath $stage -DestinationPath $candidateZip -CompressionLevel Optimal
Get-FileHash -LiteralPath $candidateZip -Algorithm SHA256
```

This ZIP contains a `portable` directory; open that directory to run `Install.cmd`. Its payload uses the already built DLLs without rebuilding or changing them. Source ZIP and Git bundle exports are separate operations after the intended source commit; neither personal evidence nor private native-reference assets belongs in those exports.
