# Validation status

This record distinguishes source/package checks from actual gameplay. Do not mark a new version accepted solely because an older version loaded successfully.

| Check | Scope | Current status |
| --- | --- | --- |
| Existing 51-ID configuration and Chinese menu | Previous installed migration version | User observed 52 menu entries / 51 unique IDs, all Chinese |
| Saved older objects | Previous installed migration version | Save copy loaded; all configured prefabs registered |
| Mod Manager stale UI crash | Captured log and inspected code | Root callback mechanism identified; new compatibility code has separate offline tests |
| New helper/IL hook | New version | See `patch/verify-patch.ps1` and `patch/test-compatibility.ps1` results |
| Payload builder | New version | Ten fixture regressions pass; these use synthetic metadata, not real game animations |
| Installer upgrade/restore | Isolated synthetic payloads | Base-game and DLC mode preservation, title/identity, unrelated mods and newer saves pass in PowerShell 7 and Windows PowerShell 5.1 |
| 25 original animation sets | New version | Read-only payload preflight passed for 25 source sheets and 75 compiled files, including source/specification/authoring-code/resource hashes; final visual and gameplay acceptance are recorded separately |
| Old volcano selection after fix | New version, actual game | Pending |
| Morph, save and reload | New version, actual game | Pending |
| Original animation lifecycle and study indicator | New version, actual game | Pending |
| Final portable install/restore | Exact final archive | Pending |

## Required live acceptance

Record the game build, DLC combination, mod versions and test-save identity without publishing personal save contents.

1. Open/close the mod list, load a save copy, allow the delayed UI callback window to elapse, and verify no disposed-button exception occurs.
2. Select old native and migrated volcanoes, cycle the Chinese target button repeatedly, and verify the selected name matches the actual target.
3. Perform a real transformation, save, reload, and confirm the geyser and selection remain correct.
4. Confirm all 51 configured resources load. Review all 25 original sets' compiled previews and check volcano, spring and vent states in-game, including dormant/overpressure, eruption, end behavior and study markers.
5. Verify output/timing settings are unchanged and existing geothermal tuning remains available.
6. Install/restore the exact staged package in an isolated alternate Documents tree. Preserve unrelated mod settings and later saves.

Only then update `config/release.json`'s `runtime_acceptance` and the final release notes. Each status should name its evidence rather than silently replacing a pending row with a blanket success statement.
