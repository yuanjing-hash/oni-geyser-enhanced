# Validation status

This record distinguishes source/package checks from actual gameplay. Do not mark a new version accepted solely because an older version loaded successfully.

| Check | Scope | Current status |
| --- | --- | --- |
| Existing 51-ID configuration and Chinese menu | Previous installed migration version | User observed 52 menu entries / 51 unique IDs, all Chinese |
| Saved older objects | Previous installed migration version | Save copy loaded; all configured prefabs registered |
| Mod Manager stale UI crash | Captured log and inspected code | Root callback mechanism identified; new compatibility code has separate offline tests |
| New helper/IL hook | New version | Cecil/IL checks and 22 real-Harmony fixture assertions pass; actual game logs confirm disposed-UI guard installed |
| Payload builder | New version | Ten fixture regressions pass; these use synthetic metadata, not real game animations |
| Installer upgrade/restore | Isolated synthetic payloads | Base-game and DLC mode preservation, title/identity, unrelated mods and newer saves pass in PowerShell 7 and Windows PowerShell 5.1 |
| 25 original animation sets | New version | All 25 compiled and visually reviewed; 2,925 frames, 9,250 elements and 75 resources pass independent audit; six pipeline regressions pass |
| Real game load | Build 766087, Spaced Out active | All 51 configuration IDs and 25 new animation keys processed; existing test-save copy loaded; no Exception or ERROR entries at the captured checkpoint |
| Old volcano selection after fix | New version, actual game | Pending |
| Morph, save and reload | New version, actual game | Pending |
| Original animation lifecycle and study indicator | New version, actual game | Pending |
| Portable install/restore | Exact staged runtime payload | All 89 mod files and config hash-match after isolated installation; activation and previous local folder restore; later save remains intact. Archive verification is recorded with delivery |

## Current live handoff

On 2026-12-04 the new version was installed after a 303-file verified host backup. The game requested one restart for an unrelated More Large Plants Workshop update, then loaded the test-save copy. The original colony save was unchanged at the handoff checkpoint. The user chose to perform the remaining interactive tests. Old-volcano clicks, transformation/save/reload, complete animation lifecycle, research indicators and sound remain pending until their results are recorded; successful load alone does not close them.

Private captured logs and backup manifests stay outside Git. All 25 texture atlases are 2048 by 2048 (400 MiB aggregate uncompressed RGBA); actual gameplay performance and audio have not been benchmarked. The payload includes no new sound files or explicit native-sound remapping.

Upstream text files are preserved byte-for-byte against their source hashes. Their inherited CRLF/trailing whitespace is exempted from whitespace lint through `config/upstream/** -text -whitespace`; authored code and documentation remain checked.

## Required live acceptance

Record the game build, DLC combination, mod versions and test-save identity without publishing personal save contents.

1. Open/close the mod list, load a save copy, allow the delayed UI callback window to elapse, and verify no disposed-button exception occurs.
2. Select old native and migrated volcanoes, cycle the Chinese target button repeatedly, and verify the selected name matches the actual target.
3. Perform a real transformation, save, reload, and confirm the geyser and selection remain correct.
4. Confirm all 51 configured resources load. Review all 25 original sets' compiled previews and check volcano, spring and vent states in-game, including dormant/overpressure, eruption, end behavior and study markers.
5. Verify output/timing settings are unchanged and existing geothermal tuning remains available.
6. Install/restore the exact staged package in an isolated alternate Documents tree. Preserve unrelated mod settings and later saves.

Only then mark `config/release.json`'s `runtime_acceptance` fully passed and finalize the release notes. A partial status may record completed load checks while explicitly retaining interactive checks as pending. Each status should name its evidence rather than silently replacing a pending row with a blanket success statement.
