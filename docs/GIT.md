# Git maintenance and moving the project

The local installation is now 1.0.36.5 (“模型修改增强版”), installed after separate
user authorization with verified backups and file hashes on 2026-12-04.
Actual-game acceptance remains pending. `main` retains the previous V2 source
baseline at `182088c`; V3 development uses `art/v3-steel-study` and provides
manual copy/paste delivery. Workshop preparation now continues separately on
`workshop/1.0.36.6` from `9117bcd`, with no change to the installed version. Existing ZIPs and Git bundles retain their export-time
state, before this local installation. Previous commits and 1.0.36.2/3/4 archives
remain historical evidence. Nothing has been pushed to GitHub or uploaded to Workshop.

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

Before public publication, complete the private-subscription and gameplay steps
in [VALIDATION.md](VALIDATION.md). The Workshop candidate includes configuration
initialization/migration described in [WORKSHOP.md](WORKSHOP.md). Decide any
additional independent-contribution open-source license before adding the intended remote. No remote URL or
publication identity is assumed here.
