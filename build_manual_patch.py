"""Stage the verified payload as a manual-copy patch, without host installation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

from build_payload import BuildError, DLL_NAMES, ROOT, UPSTREAM_FILES, read_json, require_file, sha256


def stage(root: Path, payload: Path, output: Path) -> dict:
    root, payload, output = root.resolve(), payload.resolve(), output.resolve()
    if output.exists():
        raise BuildError(f"Output already exists; choose a fresh directory: {output}")
    release = read_json(root / "config/release.json")
    if release["local_directory"] != "CustomizeGeyserComplete" or release["static_id"] != "CustomizeGeyser":
        raise BuildError("Save-compatible directory and static ID must not change")
    local = "local/" + release["local_directory"] + "/"
    allowed = {"CustomizeGeyser.json"}
    allowed.update(local + name for name in (*DLL_NAMES, *UPSTREAM_FILES,
                   "LICENSE", "THIRD_PARTY_NOTICES.md", "docs/licenses/CustomizeGeyser.LICENSE",
                   "mod.yaml", "mod_info.yaml"))
    sets = read_json(root / "original-art/manifest.json")["sets"]
    if len(sets) != 25 or len({s["id"] for s in sets}) != 25:
        raise BuildError("Expected 25 unique original sets")
    for spec in sets:
        asset = "oni_original_" + spec["id"]
        if spec["asset_name"] != asset or any(c not in "abcdefghijklmnopqrstuvwxyz_0123456789" for c in asset):
            raise BuildError("Invalid original asset name")
        allowed.update(local + f"anim/assets/{asset}/{asset}{suffix}"
                       for suffix in (".png", "_build.bytes", "_anim.bytes"))
    report = read_json(payload / "build-manifest.json")
    if (report.get("version") != release["version"] or
            [report.get(k) for k in ("unique_types", "original_animation_sets", "native_animation_references")] != [51, 25, 26]):
        raise BuildError("Payload version or coverage differs from current release")
    if set(report.get("files", {})) != allowed or len(allowed) != 90:
        raise BuildError("Payload manifest differs from the exact 90-file allowlist")
    actual = {p.relative_to(payload).as_posix() for p in payload.rglob("*") if p.is_file()}
    if actual != allowed | {"build-manifest.json"}:
        raise BuildError("Payload contains missing or unlisted files")
    for name in sorted(allowed):
        source = require_file(payload / name)
        if source.is_symlink() or not source.resolve().is_relative_to(payload):
            raise BuildError(f"Payload file escapes its directory: {name}")
        if sha256(source) != report["files"][name]:
            raise BuildError(f"Payload hash mismatch: {name}")
    mod = (payload / local / "mod.yaml").read_text(encoding="utf-8")
    if (f'title: {json.dumps(release["title"], ensure_ascii=False)}\n' not in mod or
            f'staticID: {release["static_id"]}\n' not in mod):
        raise BuildError("Payload display name or static ID differs from current release")
    documents = {
        "使用说明.txt": root / "package/使用说明.txt",
        "docs/GEYSERS.md": root / "docs/GEYSERS.md",
        "docs/VALIDATION.md": root / "docs/VALIDATION.md",
        f'docs/RELEASE-{release["version"]}.md': root / f'docs/RELEASE-{release["version"]}.md',
        "docs/build-manifest.json": payload / "build-manifest.json",
    }
    for source in documents.values():
        require_file(source)
    for relative, source in [("mods/" + name, payload / name) for name in sorted(allowed)] + list(documents.items()):
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        if sha256(destination) != sha256(source):
            raise BuildError(f"Copied file hash mismatch: {relative}")
    files = {p.relative_to(output).as_posix(): sha256(p) for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "SHA256SUMS.txt").write_text("".join(f"{digest}  {name}\n" for name, digest in files.items()), encoding="utf-8")
    return {"version": release["version"], "title": release["title"], "data_files": len(allowed),
            "files": files, "host_installation": "not performed", "runtime_acceptance": release["runtime_acceptance"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = stage(ROOT, args.payload, args.output)
    except (BuildError, KeyError, OSError) as error:
        parser.exit(1, f"Manual patch refused: {error}\n")
    print(f'Staged {result["title"]} {result["version"]}: {result["data_files"]} data files; not installed.')


if __name__ == "__main__":
    main()
