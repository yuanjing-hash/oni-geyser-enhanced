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
- `original-art/build/validation.json` with schema 1, passed status, source hashes, full manifest-entry hashes, authoring-code hashes, resource hashes, clips and symbols for every set.

Every set needs `inactive`, `shake`, `erupt`, `tracker` and `geotracker_target`. Diagnostic/placeholder output is rejected. Missing sources, missing validation, changed source bytes, changed motion/anchor specifications, changed authoring code and changed compiled bytes are all hard failures. Use the exact conversion and preview commands in the animation pipeline's README.

## Assemble a payload

```powershell
python -m unittest discover -s docs/tests -v
python -m py_compile build_payload.py
powershell -NoProfile -ExecutionPolicy Bypass -File ./docs/tests/test_install_upgrade.ps1
python ./build_payload.py --output ./build/release-1.0.36.2/payload
```

The output path must not exist. Choose a new path for each build; this prevents a successful rebuild from retaining old third-party animation files. Failed preflight leaves the output untouched. An I/O failure during copying may leave an incomplete new directory; it must not be distributed without a successful build manifest.

`config/CustomizeGeyser.json` already contains the requested 1.2x output and 0.8x active/dormant season values. The build only changes animation references. It never rescales those values, changes save IDs, or reads a local backup directory.

The report `payload/build-manifest.json` records all payload file hashes, original-sheet hashes, type counts, version and declared runtime acceptance status. A successful report proves packaging consistency, not live gameplay.

The installer regression uses isolated synthetic payloads to verify base-game and DLC upgrade activation, title/identity, exact activation rollback, unrelated mod preservation and retention of newer saves. It does not install into the real game directory or establish runtime validity of the synthetic files.

## Prepare the portable directory

Use a new staging directory containing the freshly built `payload` folder. Copy the tracked `Install.cmd`, `Install.ps1`, `Restore.ps1` and user-facing text/TSV files from `package/` into that staging directory. Do not copy the existing ignored `package/payload/`, which may contain a previous personal migration build.

Include the original-art source and build documentation in a separate source archive or clearly separated source directory. The runtime payload needs compiled resources only. Keep the original ZIP and backups intact.

Before creating the final archive, run the alternate-Documents install/restore fixture and the live checks in [VALIDATION.md](VALIDATION.md), update the acceptance record, and generate a SHA-256 list for the exact staged files. Never put colony saves, player logs, credentials, download caches or personal backup manifests in a public artifact.
