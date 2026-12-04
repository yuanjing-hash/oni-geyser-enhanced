# Git maintenance and moving the project

The repository uses the `main` branch. Separate commits record the previous portable baseline, the disposed-UI crash guard, original animation authoring and portable release preparation. There is no configured GitHub remote and nothing has been pushed or uploaded to Workshop.

The portable package runs without Git. Copy the complete runtime ZIP to another Windows computer, extract it and run `Install.cmd` after closing the game.

For continued development, the source ZIP contains the tracked files at its named commit. The Git bundle also contains the complete local commit history and branch reference. Restore a development repository with:

```powershell
git clone CustomizeGeyser-1.0.36.3-history.bundle CustomizeGeyser
cd CustomizeGeyser
git log --oneline
```

The bundle is an offline Git transport, not an installer. It excludes untracked local backups, saves, player logs, tools and build outputs. Follow [BUILD.md](BUILD.md) to obtain the pinned build tools and compile against an installed compatible game. Runtime DLLs are in the separate portable ZIP.

The command above uses the candidate version's intended bundle name. A bundle/source archive is available only after the corresponding source commit is made and exported; candidate metadata alone does not create those files. Keep the prior 1.0.36.2 archives and bundle as historical deliverables.

Before a future publication, finish [VALIDATION.md](VALIDATION.md), decide the independent-contribution license and Workshop configuration delivery described in [WORKSHOP.md](WORKSHOP.md), then add the intended GitHub remote. No remote URL, account or publication identity is assumed here.
