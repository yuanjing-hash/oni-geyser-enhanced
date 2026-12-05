"""Build a complete original-art payload from versioned source data.

The output must be a fresh directory. Personal backups and old third-party
animation directories are deliberately not build inputs.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import importlib.util
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED_CLIPS = {"inactive", "shake", "erupt", "tracker"}
UPSTREAM_FILES = (
    "strings_zh.pot", "strings_.pot", "strings_NEW.pot", "element IDs.txt",
    "default geyser IDs.txt", "Changelog.md", "CustomizeGeyser - README.txt",
)
DLL_NAMES = ("CustomizeGeyser.dll", "CustomizeGeyserPortable.dll")
AUTHORING_FILES = ("build_animations.py", "kanim.py")
SAFE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
FOOD_TYPES = frozenset({"sleet_wheat_geyser", "pincha_pepper_geyser", "mushroom_geyser"})
EXPERIMENTAL_TYPES = frozenset({"petroleum_reservoir_vent", "liquid_hydrogen_spring", "liquid_oxygen_spring"})
EXPANSION_TYPES = FOOD_TYPES | EXPERIMENTAL_TYPES


class BuildError(ValueError):
    """An incomplete source tree cannot become a release payload."""


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise BuildError(f"Cannot read {path}: {error}") from error


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_file(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise BuildError(f"Missing or empty required file: {path}")
    return path


def authoring_sha256(art_root):
    # This byte contract is shared with original-art/build_animations.py.
    # Keep the payload builder dependency-free; do not import its Pillow runtime.
    digest = hashlib.sha256()
    for filename in AUTHORING_FILES:
        path = require_file(art_root / filename)
        digest.update(filename.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def provenance_verifier(art_root):
    # Share the authoring pipeline's stdlib-only checks; importing the animation
    # compiler here would also require its image-rendering dependencies.
    path = require_file(art_root / "provenance.py")
    spec = importlib.util.spec_from_file_location("oni_art_provenance", path)
    if spec is None or spec.loader is None:
        raise BuildError("Cannot load the original-art provenance verifier")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.inspect


def child_path(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise BuildError(f"Manifest path escapes its source tree: {relative}")
    return path


def unique_rows(rows, key, label):
    indexed = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not SAFE_NAME.fullmatch(value):
            raise BuildError(f"Invalid {label} {key}: {value!r}")
        if value in indexed:
            raise BuildError(f"Duplicate {label} {key}: {value}")
        indexed[value] = row
    return indexed


def load_expansion(path):
    expansion = read_json(path)
    if expansion.get("schema_version") != 1:
        raise BuildError("Unsupported expansion geyser catalog schema")
    entries = unique_rows(expansion["Geysers"], "id", "expanded geyser")
    weights = expansion["RNGTable"]
    if not isinstance(weights, dict) or entries.keys() != EXPANSION_TYPES or weights.keys() != EXPANSION_TYPES:
        raise BuildError("The expanded catalog and spawn weights must cover the six new IDs")
    if (any(type(weight) is not int or weight < 0 for weight in weights.values()) or
            any(weights[key] != 1 for key in FOOD_TYPES) or any(weights[key] != 0 for key in EXPERIMENTAL_TYPES) or
            any(row.get("IsGeneric") is not True for row in entries.values())):
        raise BuildError("Expanded geyser weights or native registration differ from the opt-in catalog")
    return entries, weights


def load_sources(root, art_root, patch_root, *, expanded=False):
    config = read_json(root / "config/CustomizeGeyser.json")
    release = read_json(root / "config/release.json")
    geysers = unique_rows(config["Geysers"], "id", "geyser")
    with (root / "config/animation-coverage.tsv").open(encoding="utf-8-sig", newline="") as handle:
        coverage = unique_rows(list(csv.DictReader(handle, delimiter="\t")), "id", "coverage")
    if len(geysers) != 51 or geysers.keys() != coverage.keys():
        raise BuildError("Configuration and coverage must contain the same 51 unique IDs")
    originals = {key for key, row in coverage.items() if row["recommended_action"].startswith("Create original")}
    if len(originals) != 25:
        raise BuildError("Coverage must require 25 original sets and retain 26 native references")

    extension_path = root / "config/expansion-geysers.json"
    extra_ids = set()
    if expanded or extension_path.is_file():
        additions, weights = load_expansion(extension_path)
        extra_ids = set(additions)
        if geysers.keys() & extra_ids:
            raise BuildError("Expanded IDs collide with the save-compatible catalog")
        if expanded:
            config["Geysers"].extend(additions.values())
            config["RNGTable"].update(weights)
            config.update(GenerateFoodGeysers=False, GenerateResourceReservoirs=False)
            geysers.update(additions)
            originals.update(extra_ids)

    manifest = read_json(art_root / "manifest.json")
    if manifest.get("schema_version") != 1:
        raise BuildError("Unsupported original-art manifest schema")
    sets = unique_rows(manifest["sets"], "id", "original-art")
    # Historical manual bundles only select the original 25 sets, even after
    # the current authoring manifest is promoted to the expanded release.
    if sets.keys() != originals and (expanded or sets.keys() != originals | extra_ids):
        raise BuildError(f"Original-art manifest must cover exactly the required {len(originals)} IDs")
    unique_rows(manifest["sets"], "asset_name", "asset")
    validation = read_json(art_root / "build/validation.json")
    if validation.get("schema_version") != 1 or validation.get("status") != "passed":
        raise BuildError("The original-art pipeline has not passed resource validation")
    if validation.get("diagnostic") is not False:
        raise BuildError("Diagnostic placeholder art cannot be released")
    validated = unique_rows(validation["sets"], "id", "validated-art")
    if validated.keys() != sets.keys():
        raise BuildError("Validation must cover exactly the original-art manifest IDs")
    sets = {key: value for key, value in sets.items() if key in originals}
    authoring_hash = authoring_sha256(art_root)
    inspect_provenance = provenance_verifier(art_root)

    resources, source_hashes, provenance_hashes = [], {}, {}
    for geyser_id, entry in sets.items():
        asset = entry["asset_name"]
        if asset != "oni_original_" + geyser_id or entry.get("animation") != asset + "_kanim":
            raise BuildError(f"Unexpected original animation key for {geyser_id}")
        for field in ("shape", "width", "height"):
            if entry.get(field) != geysers[geyser_id].get(field):
                raise BuildError(f"Original art changes {field} for {geyser_id}")
        source = require_file(child_path(art_root, entry["source"]))
        source_hashes[geyser_id] = sha256(source)
        report = validated[geyser_id]
        if report.get("asset_name") != asset:
            raise BuildError(f"Validated asset does not match {geyser_id}")
        if report.get("source_sha256", "").lower() != source_hashes[geyser_id]:
            raise BuildError(f"Source sheet changed after validation: {geyser_id}")
        spec_hash = hashlib.sha256(json.dumps(entry, sort_keys=True).encode("utf-8")).hexdigest()
        if report.get("spec_sha256") != spec_hash:
            raise BuildError(f"Animation specification changed after validation: {geyser_id}")
        if report.get("authoring_sha256") != authoring_hash:
            raise BuildError(f"Animation authoring code changed after validation: {geyser_id}")
        provenance = inspect_provenance(art_root, entry)
        if provenance.get("verified") is not True:
            raise BuildError(f"Original-art provenance is invalid for {geyser_id}: {provenance.get('error')}")
        if (report.get("provenance_verified") is not True or
                report.get("provenance_sha256") != provenance["sha256"]):
            raise BuildError(f"Original-art provenance changed after validation: {geyser_id}")
        provenance_hashes[geyser_id] = provenance["sha256"]
        if not REQUIRED_CLIPS.issubset(report.get("clips", [])):
            raise BuildError(f"Incomplete animation lifecycle: {geyser_id}")
        if "geotracker_target" not in report.get("symbols", []):
            raise BuildError(f"Missing study marker anchor: {geyser_id}")
        for suffix in (".png", "_build.bytes", "_anim.bytes"):
            filename = asset + suffix
            relative = f"anim/assets/{asset}/{filename}"
            file = require_file(art_root / "build/runtime" / relative)
            recorded = report.get("files", {}).get(filename, "")
            if not isinstance(recorded, str) or sha256(file) != recorded.lower():
                raise BuildError(f"Resource changed after validation: {filename}")
            resources.append((file, relative))

    upstream = root / "config/upstream"
    provenance = read_json(upstream / "provenance.json")
    known_hashes = {row["path"]: row["sha256"].lower() for row in provenance["files"]}
    for filename in UPSTREAM_FILES:
        file = require_file(upstream / filename)
        if sha256(file) != known_hashes.get(filename):
            raise BuildError(f"Upstream resource changed without provenance update: {filename}")
    dlls = [require_file(patch_root / name) for name in DLL_NAMES]
    for dll in dlls:
        if dll.read_bytes()[:2] != b"MZ":
            raise BuildError(f"Invalid assembly header: {dll.name}")
    notices = [require_file(root / path) for path in (
        "LICENSE", "THIRD_PARTY_NOTICES.md", "docs/licenses/CustomizeGeyser.LICENSE",
    )]
    return dict(config=config, release=release, sets=sets, resources=resources,
                source_hashes=source_hashes, provenance_hashes=provenance_hashes,
                upstream=upstream, dlls=dlls, notices=notices)


def translated_strings(source, geysers):
    source = source.replace(
        'msgctxt "CustomizeGeyser.LOCSTRINGS.Enabled_ToolTip"\nmsgid ""\nmsgstr ""',
        'msgctxt "CustomizeGeyser.LOCSTRINGS.Enabled_ToolTip"\nmsgid "Enable geyser customization"\nmsgstr "启用间歇泉自定义配置"',
    )
    for row in geysers:
        key = "CustomizeGeyser.TAG.geyser_" + row["id"]
        if f'msgctxt "{key}"' in source:
            continue
        name = re.sub(r"<[^>]+>", "", row["Name"])
        source += ("\nmsgctxt " + json.dumps(key) + "\nmsgid " + json.dumps("geyser_" + row["id"])
                   + "\nmsgstr " + json.dumps(name, ensure_ascii=False) + "\n")
    return source


def build(root, art_root, patch_root, output):
    output = output.resolve()
    if output.exists():
        raise BuildError(f"Output already exists; choose a fresh directory to prevent stale files: {output}")
    sources = load_sources(root, art_root, patch_root)
    config = copy.deepcopy(sources["config"])
    for row in config["Geysers"]:
        if row["id"] in sources["sets"]:
            row["anim"] = sources["sets"][row["id"]]["animation"]
    release = sources["release"]
    if release["local_directory"] != "CustomizeGeyserComplete" or release["static_id"] != "CustomizeGeyser":
        raise BuildError("Save-compatible directory and static ID must not change")
    local = output / "local" / release["local_directory"]
    local.mkdir(parents=True)
    (output / "CustomizeGeyser.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for dll in sources["dlls"]:
        shutil.copy2(dll, local / dll.name)
    for filename in UPSTREAM_FILES:
        shutil.copy2(sources["upstream"] / filename, local / filename)
    (local / "strings_zh.pot").write_text(translated_strings(
        (local / "strings_zh.pot").read_text(encoding="utf-8-sig"), config["Geysers"]), encoding="utf-8")
    for source, relative in sources["resources"]:
        target = local / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for notice in sources["notices"]:
        target = local / notice.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(notice, target)
    (local / "mod.yaml").write_text(
        f'title: {json.dumps(release["title"], ensure_ascii=False)}\n'
        f'description: {json.dumps(release["description"], ensure_ascii=False)}\n'
        f'staticID: {release["static_id"]}\n', encoding="utf-8")
    (local / "mod_info.yaml").write_text(
        f'supportedContent: {release["supported_content"]}\n'
        f'minimumSupportedBuild: {release["minimum_supported_build"]}\n'
        f'APIVersion: {release["api_version"]}\nversion: {release["version"]}\n', encoding="utf-8")
    report = dict(schema_version=1, version=release["version"], unique_types=51,
                  original_animation_sets=25, native_animation_references=26,
                  runtime_acceptance=release["runtime_acceptance"],
                  config_source_sha256=sha256(root / "config/CustomizeGeyser.json"),
                  original_source_sha256=sources["source_hashes"],
                  original_provenance_sha256=sources["provenance_hashes"],
                  files={p.relative_to(output).as_posix(): sha256(p)
                         for p in sorted(output.rglob("*")) if p.is_file()})
    (output / "build-manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art-root", type=Path, default=ROOT / "original-art")
    parser.add_argument("--patch-root", type=Path, default=ROOT / "patch")
    parser.add_argument("--output", type=Path, default=ROOT / "build/payload")
    args = parser.parse_args()
    try:
        report = build(ROOT, args.art_root.resolve(), args.patch_root.resolve(), args.output)
    except (BuildError, KeyError, OSError) as error:
        parser.exit(1, f"Build refused: {error}\n")
    print(f'Built {report["version"]}: 51 types, 25 original sets, 26 native references. Runtime acceptance: {report["runtime_acceptance"]}.')
    print(f"Payload: {args.output.resolve()}")


if __name__ == "__main__":
    main()
