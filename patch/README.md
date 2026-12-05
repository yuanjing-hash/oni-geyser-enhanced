# Reproducible Customize Geyser patch

## Workshop bootstrap and geyser timing (1.0.36.8)

Workshop builds are separate from the retained manual 1.0.36.5 binaries:

```powershell
pwsh ./patch/build-patch.ps1 -Workshop -OutputDirectory ./build/workshop-runtime -GameManaged '<game>/OxygenNotIncluded_Data/Managed' -CecilPath '<tools>/Mono.Cecil.dll'
pwsh ./patch/verify-patch.ps1 -PatchRoot ./build/workshop-runtime -CecilPath '<tools>/Mono.Cecil.dll'
pwsh ./patch/test-workshop.ps1 -GameManaged '<game>/OxygenNotIncluded_Data/Managed' -DefaultConfig '<staging>/content/defaults/CustomizeGeyser.json'
pwsh ./patch/test-workshop-upstream.ps1 -GameManaged '<game>/OxygenNotIncluded_Data/Managed' -CecilPath '<tools>/Mono.Cecil.dll' -PatchRoot ./build/workshop-runtime -DefaultsDirectory '<staging>/content/defaults'
pwsh ./patch/test-compatibility.ps1 -GameManaged '<game>/OxygenNotIncluded_Data/Managed' -HelperPath ./build/workshop-runtime/CustomizeGeyserPortable.dll -OutputDirectory ./patch/test-results/workshop-compatibility
pwsh ./patch/test-geyser-dormancy.ps1 -GameManaged '<game>/OxygenNotIncluded_Data/Managed'
```

`-OutputDirectory` must be fresh. `-Workshop` requires it and does not overwrite
the manual helper/patched DLLs in `patch/`. Its validation report records the two
DLL hashes and verifies identity, retained label/compatibility hooks and the
bootstrap-before-config ordering. It also verifies registration of both geyser
timing hooks. The Workshop builder checks this report.

The original generic `Shared.BaseSettings<T>` is `beforefieldinit`, so its
singleton can initialize before `FumiKMod.OnLoad` runs. The Workshop patch
prepends `WorkshopEntry.Ensure(Util.RootFolder())` directly to its static
constructor before the original `TryLoad`. The helper locates the physical
mod content directory, checks current-DLC enabled duplicates, and reads bundled
`defaults/CustomizeGeyser.json` plus `defaults/workshop-manifest.json`. These
inputs must have schema 1, the package version compiled into the helper, the exact default-file
SHA-256 and explicit per-ID historical animation names. No game DLL is packaged.

Missing configuration receives the exact built 51-type defaults. Existing valid
JSON retains user values, unknown fields and extra type IDs; missing fields/IDs
are filled, and only explicitly listed obsolete animation references migrate.
No balance multiplier runs at startup. Legacy schema versions up to 13 normalize
to 13 so the upstream typed loader does not rewrite away unknown fields; future
versions are rejected before current-schema validation. Case-insensitive known
keys retain their values. Ambiguous duplicate aliases stop without writing.
Known field types include nullable Int32/Single and the actual shape enum, plus
nested RNG/Tuning settings; malformed current-schema input is backed up before
recovery. Every changed original is retained byte-for-byte under
`mods/CustomizeGeyserWorkshopBackups/CustomizeGeyser-<UTC timestamp>-<GUID>.json`,
then replaced atomically. Failed backup/replacement leaves the old file intact.
Repeated startup of an already complete configuration performs no write.

The runtime conflict check runs before configuration changes and uses
`IsEnabledForActiveDlc()`. It does not edit global activation. Users must still
disable the original Customize Geyser, More Geysers and local duplicate before
enabling this Workshop item: assembly `LoadFrom` can unify same-identity DLLs
before this helper executes, so no guard can promise to handle every load order.

Tests use explicit isolated roots only. The upstream integration test rewrites
the test copy's root-folder calls before execution, preserves the actual
`BaseSettings` singleton/`TryLoad`/`JsonTool` and typed state, substitutes only
constructor UI formatting/hash services, and makes `TrySave`/`OnError` fail the
test rather than silently falling back. It runs under PowerShell 7/CoreCLR
because the current game DLLs contain default interface methods unsupported by
the .NET Framework test host. This checks configuration integration, not a
running game or a real Steam subscription.

The patch keeps CustomizeGeyser's assembly and component identities so existing saves can still resolve their components. It modifies Chinese target labels, saved-selection normalization and immediate target-button refresh, then adds an optional disposed-UI guard for Mod Manager's delayed sorting callback.

The geyser timing repair keeps the native scheduler handle for each dormant or
idle wait. If a modifier changes the relevant durations, the patch cancels that
wait and recalculates the deadline from the game's phase functions. A restored or
retimed dormant geyser already in its active season resumes through idle.
Normal dormant boundaries retain the original pre-eruption transition, and
the eruption and recovery phases keep their existing transitions. The focused
offline fixture uses the real Harmony library and models save restoration,
changed deadlines, reentrant state entry and state cleanup.

## Build inputs

- Windows with PowerShell 7 and the .NET Framework C# compiler at `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`.
- A compatible installed game's `OxygenNotIncluded_Data\Managed` folder. The reviewed build is 766087 and includes Harmony 2.4.2. The compiler references the existing Harmony, Unity core and, when present, netstandard facade.
- Mono.Cecil supplied through `-CecilPath`.
- The reviewed original Customize Geyser 1.0.36 DLL, SHA-256 `6E8F5B81A9878668FECC86883B17BBD6502C456B07CEBE3E5E3A419116C4E5BB`. The build rejects other source bytes. With no `-SourceMod`, it checks the current user's Documents mod directory for Steam item 1861107947. Use `-SourceMod` to select an explicit verified copy if Steam has updated the installed version.

No game, Harmony, Mono.Cecil or Mod Manager assembly is copied into the gameplay payload by these scripts.

## Commands

From the repository root, replace the example input paths with your own:

```powershell
pwsh ./patch/build-patch.ps1 -GameManaged 'D:\Games\OxygenNotIncluded\OxygenNotIncluded_Data\Managed' -CecilPath 'D:\BuildTools\Mono.Cecil.dll'
pwsh ./patch/verify-patch.ps1 -CecilPath 'D:\BuildTools\Mono.Cecil.dll'
pwsh ./patch/test-compatibility.ps1 -GameManaged 'D:\Games\OxygenNotIncluded\OxygenNotIncluded_Data\Managed'
```

The two runtime outputs are `CustomizeGeyser.dll` and `CustomizeGeyserPortable.dll`. `patched-methods.txt` records the emitted hook instructions. Product installation and rollback are handled by the repository's separate package scripts.

## Compatibility guard contract

The added override on the existing `CustomizeGeyser.FumiKMod` calls its base `OnAllModsLoaded` implementation and then the helper installer. Once all mod assemblies are available, the helper looks up `Ony.OxygenNotIncluded.ModManager.ModVisualBuilder` dynamically.

If the exact expected member signatures are present, a Harmony prefix guards `SortButtons`. The prefix skips when the root, update button or its GameObject is absent/disposed. Unity's implicit bool checks native object lifetime, including a destroyed object whose managed wrapper is still non-null. The original method handles every healthy UI unchanged. The prefix has no exception-swallowing finalizer or catch block. Logging of skipped stale callbacks is bounded to one message per process.

Mod Manager is optional. If absent, no patch is registered. An unsupported member shape receives one warning rather than guessed reflection or a claim of protection. The reviewed installed Mod Manager is 2.3.6.802; `verify-patch.ps1` checks its actual metadata if available. It also accepts `-ModManagerDll` to inspect another explicit location.

## Validation boundaries

`verify-patch.ps1` checks 51 distinct Chinese labels, 153 saved-ID forms, fallback behavior, emitted hooks, slot/signature identity, real Unity liveness calls and the lack of a compile-time Mod Manager dependency.

`test-compatibility.ps1` executes the actual generated helper DLL with the game's real Harmony DLL and a small original Unity-lifetime test double. It reproduces the unsafe delayed-sort condition before patching, then verifies healthy sorting, stale root/button suppression, missing target, repeat installation, removed logos, unsupported signatures and propagation of unrelated errors. Fixture binaries remain in the ignored `test-results/` directory and must never be distributed as runtime dependencies.

These are offline checks. Actual mod-menu transitions, old-volcano selection, full animations, transformation, save and reload still require the installed game and a save copy. Do not treat successful compilation or fixture tests as live-game acceptance.
