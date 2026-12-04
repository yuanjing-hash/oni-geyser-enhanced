# Git maintenance and moving the project

GitHub's `main` starts from the 1.0.36.6 Workshop source with personal metadata
removed from the published history. The `v1.0.36.6` release includes a compiled
ZIP and its SHA-256 checksum under Assets. GitHub's generated source archives
contain the tracked source for the tag. The original local refs and earlier
offline exports preserve their export-time history.

The local installation is now 1.0.36.6 (“模型修改增强版”), upgraded after separate
user authorization with verified backups and exact 93-file hashes on 2026-12-04.
The global configuration bytes and activation mode were preserved. Actual-game
and Steam subscription acceptance remain pending. `main` retains the previous V2
source baseline at `182088c`; `art/v3-steel-study` retains the manual 1.0.36.5
delivery, while `workshop/1.0.36.6` contains the separate Workshop profile.
Existing ZIPs, Git bundles and the public upload directory retain their original
export-time state. The previous 1.0.36.5 installation and older versions are
backed up. No GitHub push or Workshop upload was performed by this installation.

The runtime patch works without Git. Extract its ZIP, close the game, back up
the existing local folder/config, and copy `mods` into the actual
Documents/Klei/OxygenNotIncluded directory. Then enable the local mod and disable
the two predecessors in-game. No script launcher is included in the copy package.

For continued development, the source ZIP contains the tracked files at its named
commit. The Git bundle also retains complete local history and branch references:

```powershell
git clone --branch art/v3-steel-study "模型修改增强版-1.0.36.5-Git历史.bundle" CustomizeGeyser
cd CustomizeGeyser
git log --oneline
```

This is an offline Git transport, not the runtime patch. It excludes untracked
backups, saves, logs, tools and build outputs. Follow [BUILD.md](BUILD.md) to
obtain dependencies and compile; the runtime DLLs are in the separate copy ZIP.
Generation prompts retain exact bytes through Git attributes, so cloning on
Windows does not silently change the provenance digest.

Staging does not itself create the ZIP or bundle. Main exports them after the
source commit, checks archive hashes and verifies actual Git recovery. Preserve
prior exports and the previous baseline's `main` branch.

Use [VALIDATION.md](VALIDATION.md) for the remaining gameplay regression checks.
See [WORKSHOP.md](WORKSHOP.md) for configuration initialization and migration.
