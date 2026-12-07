"""Build a fresh, runtime-only ONI Workshop upload directory and page materials.

This does not install the mod, run the game, contact Steam or create a listing.
The manual 1.0.36.5 profile and its existing deliverables remain independent.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile
import struct
import zlib

from build_payload import (BuildError, DLL_NAMES, ROOT, UPSTREAM_FILES, load_sources,
                           read_json, require_file, sha256, translated_strings)


PAGE_FILES = ("title.txt", "description.bbcode.txt", "upload-instructions.txt", "release-notes.txt")
NOTICE = "CONTRIBUTIONS-NOTICE.txt"
RUNTIME_DOCS = (NOTICE, "WORKSHOP-README.txt")
DLC_ID = re.compile(r"^[A-Z][A-Z0-9_]*$")
BILINGUAL_VERSIONS = ("1.0.36.11", "1.0.36.12")
EXPANSION_VERSIONS = ("1.0.36.9", "1.0.36.10", *BILINGUAL_VERSIONS)
CATALOGS = {"docs/GEYSERS.md": "全部泉类型表.md", "docs/GEYSERS.en.md": "Geyser-Catalog.en.md"}
LEGACY_TITLE = "自定义间歇泉 - 模型修改增强版"
BILINGUAL_TITLE = LEGACY_TITLE + " | Customize Geyser Enhanced"


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def png_size(path: Path):
    """Check PNG framing/CRCs without bringing imaging tools into packaging."""
    data = require_file(path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) > 8 * 1024 * 1024:
        raise BuildError("Preview must be a PNG no larger than 8 MiB")
    offset, size, pixels, ended = 8, None, False, False
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        kind = data[offset + 4:offset + 8]
        end = offset + 12 + length
        if end > len(data):
            raise BuildError("Preview PNG is truncated")
        payload = data[offset + 8:offset + 8 + length]
        crc = struct.unpack(">I", data[end - 4:end])[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            raise BuildError("Preview PNG chunk checksum is invalid")
        if offset == 8:
            if kind != b"IHDR" or length != 13:
                raise BuildError("Preview PNG has no valid IHDR")
            size = struct.unpack(">II", payload[:8])
            if not all(128 <= dimension <= 8192 for dimension in size):
                raise BuildError("Preview dimensions must be between 128 and 8192 pixels")
        if kind == b"IDAT":
            pixels = True
        if kind == b"IEND":
            if length != 0 or end != len(data):
                raise BuildError("Preview PNG contains trailing or malformed data")
            ended = True
            break
        offset = end
    if size is None or not pixels or not ended:
        raise BuildError("Preview PNG is incomplete")
    return size


def preview_size(path: Path):
    if path.suffix.lower() == ".png":
        return png_size(path)
    if path.suffix.lower() not in {".jpg", ".jpeg"}:
        raise BuildError("Preview must be a PNG or JPEG")
    data = require_file(path).read_bytes()
    if (len(data) > 8 * 1024 * 1024 or not data.startswith(b"\xff\xd8") or
            not data.endswith(b"\xff\xd9")):
        raise BuildError("Preview JPEG is invalid or exceeds 8 MiB")
    offset = 2
    while offset + 4 <= len(data):
        if data[offset] != 0xff:
            raise BuildError("Preview JPEG has an invalid marker")
        while offset < len(data) and data[offset] == 0xff:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker in {0xd9, 0xda}:  # EOI or start of the entropy-coded scan
            break
        length = int.from_bytes(data[offset:offset + 2], "big")
        if length < 2 or offset + length > len(data):
            raise BuildError("Preview JPEG is truncated")
        if marker in {0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}:
            if length < 8:
                raise BuildError("Preview JPEG has an invalid frame header")
            height = int.from_bytes(data[offset + 3:offset + 5], "big")
            width = int.from_bytes(data[offset + 5:offset + 7], "big")
            if not all(128 <= dimension <= 8192 for dimension in (width, height)):
                raise BuildError("Preview dimensions must be between 128 and 8192 pixels")
            return width, height
        offset += length
    raise BuildError("Preview JPEG has no readable dimensions")


def workshop_profile(root: Path):
    profile = read_json(root / "config/workshop-release.json")
    expected_title = BILINGUAL_TITLE if profile.get("version") in BILINGUAL_VERSIONS else LEGACY_TITLE
    if (profile.get("schema_version") != 1 or profile.get("bootstrap_schema_version") != 1 or
            profile.get("version") not in ("1.0.36.8", *EXPANSION_VERSIONS) or profile.get("static_id") != "CustomizeGeyser" or
            profile.get("title") != expected_title or profile.get("api_version") != 2 or
            profile.get("minimum_supported_build") != 766087):
        raise BuildError("Workshop profile differs from the reviewed Customize Geyser identity contract")
    for field in ("required_dlc_ids", "forbidden_dlc_ids"):
        ids = profile.get(field)
        if (not isinstance(ids, list) or not all(isinstance(x, str) and DLC_ID.fullmatch(x) for x in ids)
                or len(set(ids)) != len(ids)):
            raise BuildError(f"Invalid Workshop {field}")
    if set(profile["required_dlc_ids"]) & set(profile["forbidden_dlc_ids"]):
        raise BuildError("Workshop DLC requirements contradict exclusions")
    if profile.get("dlc_audit_status") != "verified-local-data":
        raise BuildError("Workshop DLC dependency audit is not complete")
    if profile["required_dlc_ids"] != ["EXPANSION1_ID"] or profile["forbidden_dlc_ids"]:
        raise BuildError("Workshop DLC metadata differs from the reviewed full-51 resource audit")
    if not str(profile.get("runtime_acceptance", "")).startswith("pending:"):
        raise BuildError("Workshop staging must not claim live subscription acceptance")
    return profile


def verify_patch(patch_root: Path, baseline_hash: str, version: str):
    report = read_json(patch_root / "workshop-patch-validation.json")
    if (report.get("schema_version") != 1 or report.get("status") != "passed" or
            report.get("version") != version or
            report.get("source_dll_sha256", "").lower() != baseline_hash.lower() or
            not all(report.get("assertions", {}).get(name) is True for name in
                    ("bootstrap_before_config", "active_dlc_conflicts_before_write", "source_identity_preserved"))):
        raise BuildError("Workshop patch has not passed the required early-bootstrap validation")
    if report.get("assertions", {}).get("dormancy_schedule_registered") is not True:
        raise BuildError("Workshop patch has not passed the required dormancy scheduling validation")
    if version in EXPANSION_VERSIONS and report.get("assertions", {}).get("expanded_runtime_registered") is not True:
        raise BuildError("Workshop patch has not passed the expanded runtime validation")
    if version in BILINGUAL_VERSIONS and report.get("assertions", {}).get("bilingual_strings_registered") is not True:
        raise BuildError("Workshop patch has not passed the bilingual strings validation")
    if set(report.get("files", {})) != set(DLL_NAMES):
        raise BuildError("Workshop patch report must contain exactly the two runtime assemblies")
    for name in DLL_NAMES:
        path = require_file(patch_root / name)
        if path.is_symlink() or not path.resolve().is_relative_to(patch_root.resolve()):
            raise BuildError("Workshop assembly escapes its build directory")
        if sha256(path) != report["files"][name].lower():
            raise BuildError(f"Workshop assembly changed after validation: {name}")
    return report


def build(root: Path, art_root: Path, patch_root: Path, output: Path, preview: Path) -> dict:
    root, art_root, patch_root = root.resolve(), art_root.resolve(), patch_root.resolve()
    output = output.resolve()
    if output.exists():
        raise BuildError(f"Output already exists; choose a fresh Workshop directory: {output}")
    profile = workshop_profile(root)
    expanded = profile["version"] in EXPANSION_VERSIONS
    bilingual = profile["version"] in BILINGUAL_VERSIONS
    sources = load_sources(root, art_root, patch_root, expanded=expanded)
    patch_report = verify_patch(patch_root, sources["release"]["source_dll_sha256"], profile["version"])
    size = preview_size(preview)
    for name in (*PAGE_FILES, *RUNTIME_DOCS):
        require_file(root / "workshop" / name)
    if (root / "workshop/title.txt").read_text(encoding="utf-8").strip() != profile["title"]:
        raise BuildError("Workshop title text differs from release metadata")

    config = copy.deepcopy(sources["config"])
    migrations = {}
    for row in config["Geysers"]:
        if row["id"] in sources["sets"]:
            original = row["anim"]
            row["anim"] = sources["sets"][row["id"]]["animation"]
            if original != row["anim"]:
                migrations[row["id"]] = [original]
    config_data = json_bytes(config)
    bootstrap = {"schema_version": 1, "package_version": profile["version"],
                 "default_config_sha256": hashlib.sha256(config_data).hexdigest(),
                 "animation_migrations": migrations}
    content = {
        "defaults/CustomizeGeyser.json": config_data,
        "defaults/workshop-manifest.json": json_bytes(bootstrap),
        "mod.yaml": (f'title: {json.dumps(profile["title"], ensure_ascii=False)}\n'
                     f'description: {json.dumps(profile["description"], ensure_ascii=False)}\n'
                     f'staticID: {profile["static_id"]}\n').encode("utf-8"),
        "mod_info.yaml": (f'minimumSupportedBuild: {profile["minimum_supported_build"]}\n'
                          f'APIVersion: {profile["api_version"]}\nversion: {profile["version"]}\n'
                          f'requiredDlcIds: {json.dumps(profile["required_dlc_ids"])}\n'
                          f'forbiddenDlcIds: {json.dumps(profile["forbidden_dlc_ids"])}\n').encode("utf-8"),
    }
    copies = {dll.name: dll for dll in sources["dlls"]}
    copies.update({name: sources["upstream"] / name for name in UPSTREAM_FILES})
    copies.update({relative: path for path, relative in sources["resources"]})
    copies.update({path.relative_to(root).as_posix(): path for path in sources["notices"]})
    copies.update({name: root / "workshop" / name for name in RUNTIME_DOCS})
    if bilingual:
        copies.update({name: require_file(root / name) for name in CATALOGS})
    # Translated strings are generated exactly as in the checked manual payload.
    copies.pop("strings_zh.pot")
    content["strings_zh.pot"] = translated_strings(
        (sources["upstream"] / "strings_zh.pot").read_text(encoding="utf-8-sig"), config["Geysers"]
    ).encode("utf-8")
    if set(content) & set(copies):
        raise BuildError("Generated and copied Workshop paths collide")
    expected = set(content) | set(copies)
    expected_count = 111 if expanded else 93
    if bilingual:
        expected_count += len(CATALOGS)
    if len(expected) != expected_count:
        raise BuildError(f"Workshop runtime differs from the reviewed {expected_count}-file allowlist")
    for relative, path in copies.items():
        target = output / "content" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        if sha256(path) != sha256(target):
            raise BuildError(f"Workshop copy hash mismatch: {relative}")
    for relative, data in content.items():
        target = output / "content" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    actual = {p.relative_to(output / "content").as_posix()
              for p in (output / "content").rglob("*") if p.is_file()}
    if actual != expected:
        raise BuildError("Workshop content contains missing or unlisted files")
    preview_name = "preview.png" if preview.suffix.lower() == ".png" else "preview.jpg"
    for name in PAGE_FILES:
        if name == "upload-instructions.txt":
            text = (root / "workshop" / name).read_text(encoding="utf-8")
            (output / name).write_text(text.replace("preview.jpg", preview_name), encoding="utf-8")
        else:
            shutil.copy2(root / "workshop" / name, output / name)
    shutil.copy2(preview, output / preview_name)
    report = dict(schema_version=1, version=profile["version"], title=profile["title"],
                  content_directory="content", content_files=len(expected), unique_types=len(config["Geysers"]),
                  original_animation_sets=len(sources["sets"]), native_animation_references=26,
                  required_dlc_ids=profile["required_dlc_ids"], forbidden_dlc_ids=profile["forbidden_dlc_ids"],
                  acceptance=profile["runtime_acceptance"], installed=False, uploaded=False,
                  preview_file=preview_name, preview_dimensions=list(size), default_config_sha256=bootstrap["default_config_sha256"],
                  migration_ids=sorted(migrations), patch_assertions=patch_report["assertions"],
                  original_source_sha256=sources["source_hashes"],
                  original_provenance_sha256=sources["provenance_hashes"],
                  files={p.relative_to(output).as_posix(): sha256(p)
                         for p in sorted(output.rglob("*")) if p.is_file()})
    (output / "release-report.json").write_bytes(json_bytes(report))
    hashes = {p.relative_to(output).as_posix(): sha256(p)
              for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in hashes.items()), encoding="utf-8")
    return report


def copy_install_archive(stage: Path, output: Path, report: dict) -> None:
    output = output.resolve()
    if output.exists():
        raise BuildError(f"Copy-install archive already exists: {output}")
    payload = {}
    bilingual = report["version"] in BILINGUAL_VERSIONS
    for relative, expected_hash in report["files"].items():
        if not relative.startswith("content/"):
            continue
        path = require_file(stage / relative)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise BuildError(f"Workshop runtime changed before local export: {relative}")
        local_name = relative[len("content/"):]
        if bilingual and local_name in CATALOGS:
            payload[CATALOGS[local_name]] = data
        else:
            payload["mods/local/CustomizeGeyserComplete/" + local_name] = data
    if len(payload) != report["content_files"]:
        raise BuildError("Incomplete copy-install runtime")
    payload["使用说明.txt"] = require_file(ROOT / "package/新版复制安装.txt").read_bytes()
    payload["泉和储石说明.md"] = require_file(ROOT / "docs/OIL-FOOD.md").read_bytes()
    if not bilingual:
        catalog = require_file(ROOT / "docs/GEYSERS.md").read_text(encoding="utf-8")
        payload["全部泉类型表.md"] = catalog.replace("(OIL-FOOD.md)", "(泉和储石说明.md)").encode("utf-8")
    payload["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(payload.items())
    ).encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(output) as archive:
        if set(archive.namelist()) != payload.keys() or any(archive.read(name) != data for name, data in payload.items()):
            raise BuildError("Copy-install archive round-trip verification failed")
    output.with_suffix(output.suffix + ".sha256").write_text(f"{sha256(output)}  {output.name}\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patch-root", type=Path, required=True)
    parser.add_argument("--art-root", type=Path, default=ROOT / "original-art")
    parser.add_argument("--preview", type=Path, default=ROOT / "workshop/preview.jpg")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-zip", type=Path, help="Export the verified runtime as a copy-install ZIP.")
    args = parser.parse_args()
    try:
        report = build(ROOT, args.art_root, args.patch_root, args.output, args.preview)
        if args.local_zip:
            copy_install_archive(args.output, args.local_zip, report)
    except (BuildError, KeyError, OSError) as error:
        parser.exit(1, f"Workshop build refused: {error}\n")
    print(f'Staged {report["title"]} {report["version"]}: {report["content_files"]} runtime files. Not installed or uploaded.')
    print(f'Uploader content directory: {(args.output / "content").resolve()}')


if __name__ == "__main__":
    main()
