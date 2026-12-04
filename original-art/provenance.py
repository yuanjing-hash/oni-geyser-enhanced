"""Dependency-free provenance checks shared by authoring and release preflight."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def inspect(root: Path, spec: dict) -> dict:
    """Verify the selected generation chain and fingerprint its actual inputs.

    The digest covers one entry, not the whole batch manifest. Adding another
    reviewed geyser cannot invalidate a previously compiled generation chain.
    """
    root = root.resolve()

    def local(name) -> Path:
        if not isinstance(name, str) or not name:
            raise ValueError("Missing provenance dependency path")
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Provenance dependency escapes original-art")
        if not path.is_file():
            raise ValueError(f"Missing provenance dependency: {name}")
        return path

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    try:
        source = local(spec["source"])
        provenance_path = local(str((source.parent / "provenance.json").relative_to(root)))
        data = json.loads(provenance_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError("Unsupported provenance schema")
        entries = data.get("sets", [])
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise ValueError("Invalid provenance entries")
        matches = [entry for entry in entries if entry.get("id") == spec["id"]]
        if len(matches) != 1:
            raise ValueError("Expected one provenance entry for this geyser")
        entry = matches[0]
        source_hash = digest(source)
        if entry.get("generator") != "image_gen" or entry.get("reviewed") is not True:
            raise ValueError("Source generation has not been reviewed")
        if not isinstance(entry.get("source_sha256"), str) or entry["source_sha256"].lower() != source_hash:
            raise ValueError("Reviewed source hash changed")
        prompt_files = entry.get("prompt_files", [entry.get("prompt_file")])
        if (not isinstance(prompt_files, list) or not prompt_files or
                prompt_files[0] != entry.get("prompt_file")):
            raise ValueError("Prompt chain must start with prompt_file")
        prompts = []
        for name in prompt_files:
            prompt = local(name)
            if not prompt.read_text(encoding="utf-8").strip():
                raise ValueError("Generation prompt is empty")
            prompts.append({"path": name, "sha256": digest(prompt)})
        parent = None
        if len(prompt_files) > 1 or entry.get("parent_source") is not None:
            name = entry.get("parent_source")
            parent_hash = digest(local(name))
            if not isinstance(entry.get("parent_source_sha256"), str) or entry["parent_source_sha256"].lower() != parent_hash:
                raise ValueError("Refinement input source hash changed")
            parent = {"path": name, "sha256": parent_hash}
        payload = {"schema_version": 1, "entry": entry,
                   "source": {"path": spec["source"], "sha256": source_hash},
                   "prompts": prompts, "parent": parent}
        if "reference_sources" in entry:
            # Multi-image edits can use one silhouette and another style input.
            # Verify every actual input, not only the primary edit parent. Do
            # not add this key for legacy entries: their digest stays identical.
            references = entry["reference_sources"]
            if not isinstance(references, list) or not references:
                raise ValueError("Reference sources must be a nonempty ordered list")
            checked = []
            for reference in references:
                if not isinstance(reference, dict):
                    raise ValueError("Invalid reference source entry")
                name, role = reference.get("path"), reference.get("role")
                if not isinstance(role, str) or not role.strip():
                    raise ValueError("Reference source needs a role")
                actual_hash = digest(local(name))
                if not isinstance(reference.get("sha256"), str) or reference["sha256"].lower() != actual_hash:
                    raise ValueError(f"Reference input source hash changed: {name}")
                checked.append({"path": name, "sha256": actual_hash, "role": role})
            payload["reference_sources"] = checked
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return {"verified": True, "sha256": hashlib.sha256(encoded).hexdigest(), "error": None}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"verified": False, "sha256": None, "error": str(error)}
