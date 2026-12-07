# Reproducible build

## Current expansion build (1.0.36.12)

Compile the pinned upstream assembly with `patch/build-patch.ps1 -Workshop` and a fresh output directory. The Workshop build includes the two Mod Manager checkboxes, existing core scheduling hooks, food pickup, native oil-well support and two DLC5 morph targets. The 51-entry legacy preset stays separate from `config/expansion-geysers.json`, which the current Workshop profile merges into the 57-entry defaults. The modern copy-install ZIP uses the same verified Workshop runtime layout and keeps user configuration out of the installation archive.

```powershell
python ./original-art/build_animations.py build --require-complete
python ./original-art/build_animations.py validate --require-complete
python ./build_workshop.py --patch-root ./build/workshop-v1.0.36.12 --output ./dist/1.0.36.12-workshop --local-zip ./dist/oni-geyser-enhanced-v1.0.36.12.zip
```

The current build validates 31 compiled animation sets and 113 runtime files. Run `patch/test-native-morph-catalog.ps1` to verify 68 base morph targets and 70 with both DLC5 features. Run `patch/test-food-geysers.ps1`, `patch/test-oil-reservoir-morph.ps1`, `patch/test-tidal-spring-morph.ps1` and `patch/test-expansion-worldgen.ps1` against the generated assemblies. The sections below document the historical manual and Workshop profiles.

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

Edits using several reference images also retain ordered `reference_sources` entries with `path`, `sha256` and `role`. The shared verifier reads and checks every reference, including secondary style inputs, and includes them in the provenance digest. Updating a reference together with its recorded hash still invalidates the previous animation-validation digest. Entries without this optional field retain their legacy digest encoding.

Alternate authoring manifests require an isolated `--work-dir` under `original-art/build/`. For example, the V3 prototypes use `--manifest revisions/v3/manifest.json --work-dir build/prototypes/v3`. The payload builder reads only the canonical manifest, canonical complete validation report and the exact 75 listed runtime resource files. Prototype output, source revisions, native-reference comparisons and previews are never copied into the payload. Promoting an accepted revision means updating canonical source paths, prompts, provenance and manifest, then rebuilding and validating all 25 sets; a partial prototype report cannot be substituted.

## Assemble the manual-copy patch

The V3 resource set is unchanged for 1.0.36.5. Existing complete validation may
be reused when the authoring, source, spec, provenance and runtime hashes still
match. The payload builder checks these before copying; a display-name/package
change does not require re-authoring the animations.

```powershell
python -m unittest discover -s docs/tests -p 'test_*.py' -v
python -m py_compile build_payload.py build_manual_patch.py
python ./build_payload.py --output ./build/release-1.0.36.5/payload
python ./build_manual_patch.py --payload ./build/release-1.0.36.5/payload --output ./build/release-1.0.36.5/manual-patch
```

Both output directories must be fresh. Failed preflight leaves them untouched;
an I/O failure during copying may leave an incomplete new directory, which must
not be distributed without successful hash verification. These commands never
install into the user's game or modify its activation settings.

The payload builder emits the same 51 IDs and applies the 25 original animation
references from the canonical manifest. Do not distribute the source
`config/CustomizeGeyser.json` directly: its historical animation references are
replaced during payload assembly. Gameplay values are copied without further
rescaling. The 1.0.36.5 configuration retains the single 1.2x rate increase,
restores baseline year lengths and changes each year-fraction endpoint from
`p` to `1 - 0.8 * (1 - p)` (0.4/0.8 becomes 0.52/0.84). For the same saved
rolls, dormant duration is 0.8x baseline and active duration gains the removed
dormant time. Iteration parameters remain unchanged. The clean numerical
fixture in `docs/tests/fixtures/geyser-balance-baseline.json` records the original
six rate/season values per ID and its source hash; builds and tests never read
the private backup. Three balance regressions cover all 51 types, endpoint and
fixed-roll duration identities, and preservation of all nonseason settings.

`build_manual_patch.py` checks the exact 90-file data allowlist, every payload
hash, current version, 51/25/26 counts, display name and stable ID. It maps those
files into `mods/`, copies the Chinese instructions, catalog, current acceptance
record and build manifest, and creates `SHA256SUMS.txt`. The result has no
Install/Restore launchers, global `mods.json`, personal saves/logs or other mods.

```text
manual-patch/
  mods/
    CustomizeGeyser.json
    local/CustomizeGeyserComplete/   # 89 mod files
  使用说明.txt
  docs/GEYSERS.md
  docs/VALIDATION.md
  docs/RELEASE-1.0.36.5.md
  docs/build-manifest.json
  SHA256SUMS.txt
```

Export the contents of `manual-patch` as the copy/paste ZIP. Include only these
verified staged files, preserving previous archives. Source ZIP and Git history
bundle are separate exports after the source commit; do not include private
native-reference images, saves, logs or local backups.

The user copies `mods` into their actual Documents/Klei/OxygenNotIncluded folder,
then chooses the local mod in-game and disables the two predecessors. Existing
local mod/config files should be retained outside the game tree before copying;
follow the package instructions. The manual 1.0.36.5 package was installed after
separate user authorization on 2026-12-04. A later authorized local upgrade now
uses the 1.0.36.6 Workshop runtime described below, with the global configuration
preserved byte-for-byte; actual-game acceptance is pending. `main` still retains
the old 1.0.36.3 source baseline. Staging itself is not installation authorization,
and existing exported archives preserve their original export-time status.

The legacy installer/restore scripts remain in source for historical maintenance.
Their displayed name follows the new title, but they are not part of this manual
package. Historical exact-package installer tests remain attributed to 1.0.36.4
and earlier, and are not presented as new host installation results.


## Independent Workshop build (1.0.36.8)

The manual profile `config/release.json` and canonical gameplay config remain
unchanged. Workshop metadata lives in `config/workshop-release.json`;
its full 51-type resource audit requires `EXPANSION1_ID` (Spaced Out mode), minimum
build 766087 and API 2. It does not use deprecated `supportedContent`.

Build the Workshop patch to a fresh isolated directory, never over the manual DLLs:

```powershell
pwsh ./patch/build-patch.ps1 -GameManaged 'D:\Games\OxygenNotIncluded\OxygenNotIncluded_Data\Managed' -CecilPath 'D:\BuildTools\Mono.Cecil.dll' -Workshop -OutputDirectory ./build/workshop-runtime-1.0.36.8
python -m unittest discover -s docs/tests -p 'test_*.py' -v
python ./build_workshop.py --patch-root ./build/workshop-runtime-1.0.36.8 --output ./build/workshop-1.0.36.8-review
```

The patch directory must include `workshop-patch-validation.json` proving the
configuration bootstrap runs before the original read, conflict checks run before
writes, the serialized identity is retained, and the dormancy scheduling patch is
registered. Its exact two DLL hashes and
pinned upstream source hash must match. Follow the runtime patch README for its
behavior tests and IL verification commands.

`build_workshop.py` reuses the canonical payload source/provenance/art verification,
then builds an exact 93-file `content/` allowlist. It generates the final 51-type
`defaults/CustomizeGeyser.json`, with the same balanced values and 25 original
animation references as the manual package. `defaults/workshop-manifest.json`
contains schema 1, package version, the exact default-file SHA-256 and explicit
old-animation aliases derived from the canonical configuration. It copies no
personal configuration or saves. User configurations are only touched by the
runtime bootstrap after the user enables the mod.

The preview defaults to `workshop/preview.jpg`; `--preview` accepts a PNG or JPEG
with readable dimensions and validated file framing. The exact title, description,
upload instructions and release notes live under `workshop/`. Preview/page assets,
`release-report.json` and `SHA256SUMS.txt` stay outside `content/`. The builder
refuses existing output, pending DLC audits, old/manual DLLs, stale DLL hashes,
incomplete art and missing previews before staging. Build success does not mean
an actual Steam subscription or game run has been accepted.

The Uploader uses the reviewed build's `content` subdirectory and the sibling
`preview.jpg`. Do not upload the parent
folder, scripts or old migration archives. Neither builder installs or uploads.

After separate authorization, the exact 93-file content was installed locally on
2026-12-04 into the existing `CustomizeGeyserComplete` directory. The operation
used unchanged audited Install/Restore scripts in private staging plus a verified
snapshot of the existing global configuration, rather than replacing it with
bundled defaults. All 93 runtime hashes and unchanged global-config bytes were
verified. The public upload directory and previous exports were not modified;
the game's startup bootstrap and actual Steam subscription remain untested live.
