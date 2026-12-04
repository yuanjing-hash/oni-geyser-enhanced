"""Packaging regression tests using synthetic resource-validation fixtures.

These tests prove package boundaries, not real Kanim or gameplay validity.
"""
import copy
import csv
import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_payload", REPO / "build_payload.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class PayloadTests(unittest.TestCase):
    def setUp(self):
        # The sandbox's default Windows temp path can already exceed 150 chars.
        scratch = REPO / "build/tests"
        scratch.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="payload-", dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(REPO / "config", self.root / "config")
        release_path = self.root / "config/release.json"
        release = BUILDER.read_json(release_path)
        release["runtime_acceptance"] = "pending-test"
        release_path.write_text(json.dumps(release), encoding="utf-8")
        for relative in ("LICENSE", "THIRD_PARTY_NOTICES.md", "docs/licenses/CustomizeGeyser.LICENSE"):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / relative, destination)
        self.patch = self.root / "patch"
        self.patch.mkdir()
        for name in BUILDER.DLL_NAMES:
            (self.patch / name).write_bytes(b"MZ synthetic packaging fixture")
        self.art = self.root / "original-art"
        (self.art / "generated").mkdir(parents=True)
        (self.art / "prompts").mkdir()
        shutil.copy2(REPO / "original-art/provenance.py", self.art / "provenance.py")
        self.inspect_provenance = BUILDER.provenance_verifier(self.art)
        for filename in BUILDER.AUTHORING_FILES:
            (self.art / filename).write_text("# synthetic authoring fixture\n", encoding="utf-8")
        authoring_hash = BUILDER.authoring_sha256(self.art)
        config = BUILDER.read_json(self.root / "config/CustomizeGeyser.json")
        self.baseline = copy.deepcopy(config)
        configs = {row["id"]: row for row in config["Geysers"]}
        with (self.root / "config/animation-coverage.tsv").open(encoding="utf-8-sig", newline="") as handle:
            originals = [row["id"] for row in csv.DictReader(handle, delimiter="\t")
                         if row["recommended_action"].startswith("Create original")]
        sets, reports, provenance_entries = [], [], []
        for geyser_id in originals:
            asset = "oni_original_" + geyser_id
            source = self.art / "generated" / (geyser_id + ".png")
            source.write_bytes(("synthetic fixture " + geyser_id).encode())
            prompt = "prompts/" + geyser_id + ".txt"
            (self.art / prompt).write_text("Synthetic source prompt " + geyser_id, encoding="utf-8")
            provenance_entries.append(dict(id=geyser_id, generator="image_gen", reviewed=True,
                                           source_sha256=BUILDER.sha256(source), prompt_file=prompt))
            row = configs[geyser_id]
            sets.append(dict(id=geyser_id, asset_name=asset, animation=asset + "_kanim",
                             source="generated/" + source.name,
                             **{key: row[key] for key in ("shape", "width", "height")}))
            folder = self.art / "build/runtime/anim/assets" / asset
            folder.mkdir(parents=True)
            hashes = {}
            for suffix in (".png", "_build.bytes", "_anim.bytes"):
                file = folder / (asset + suffix)
                file.write_bytes(("synthetic fixture " + file.name).encode())
                hashes[file.name] = BUILDER.sha256(file)
            spec_hash = hashlib.sha256(json.dumps(sets[-1], sort_keys=True).encode("utf-8")).hexdigest()
            reports.append(dict(id=geyser_id, asset_name=asset,
                                source_sha256=BUILDER.sha256(source), files=hashes,
                                spec_sha256=spec_hash, authoring_sha256=authoring_hash,
                                clips=["inactive", "shake", "erupt", "tracker"],
                                symbols=["body", "geotracker_target"]))
        self.manifest = dict(schema_version=1, sets=sets)
        self.validation = dict(schema_version=1, status="passed", diagnostic=False, sets=reports)
        self.provenance = dict(schema_version=1, sets=provenance_entries)
        self.save_provenance()
        for entry, report in zip(sets, reports):
            provenance = self.inspect_provenance(self.art, entry)
            self.assertTrue(provenance["verified"], provenance["error"])
            report.update(provenance_verified=True, provenance_sha256=provenance["sha256"])
        self.save_metadata()

    def save_provenance(self):
        (self.art / "generated/provenance.json").write_text(json.dumps(self.provenance), encoding="utf-8")

    def save_metadata(self):
        (self.art / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        (self.art / "build/validation.json").write_text(json.dumps(self.validation), encoding="utf-8")

    def build(self, name="payload"):
        return BUILDER.build(self.root, self.art, self.patch, self.root / name)

    def assert_refused_without_output(self, message):
        with self.assertRaisesRegex(BUILDER.BuildError, message):
            self.build()
        self.assertFalse((self.root / "payload").exists())

    def add_reviewed_refinement(self):
        entry = self.provenance["sets"][0]
        prompt = "prompts/" + entry["id"] + "-refine.txt"
        (self.art / prompt).write_text("Accepted refinement prompt", encoding="utf-8")
        parent = "generated/" + entry["id"] + "-draft.png"
        (self.art / parent).write_bytes(b"accepted refinement input")
        entry.update(prompt_files=[entry["prompt_file"], prompt], parent_source=parent,
                     parent_source_sha256=BUILDER.sha256(self.art / parent))
        self.save_provenance()
        provenance = self.inspect_provenance(self.art, self.manifest["sets"][0])
        self.assertTrue(provenance["verified"], provenance["error"])
        self.validation["sets"][0]["provenance_sha256"] = provenance["sha256"]
        self.save_metadata()
        return self.art / prompt, self.art / parent

    def test_complete_build_preserves_balance_and_excludes_unlisted_resources(self):
        stale = self.art / "build/runtime/anim/assets/old_third_party"
        stale.mkdir()
        (stale / "old.png").write_bytes(b"must not be copied")
        asset = self.manifest["sets"][0]["asset_name"]
        for relative in (
                f"build/prototypes/v2/build/runtime/anim/assets/{asset}/{asset}.png",
                f"build/prototypes/v3/build/runtime/anim/assets/{asset}/{asset}.png",
                f"revisions/v2/generated/{asset}.png",
                f"revisions/v3/generated/{asset}.png",
                f"previews/{asset}/native-comparison.png"):
            candidate = self.art / relative
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_bytes(b"prototype or native reference: must not be copied")
        before = (self.root / "config/CustomizeGeyser.json").read_bytes()
        report = self.build()
        first = self.root / "payload"
        after = BUILDER.read_json(first / "CustomizeGeyser.json")
        for old, new in zip(self.baseline["Geysers"], after["Geysers"]):
            for key in old.keys() - {"anim"}:
                self.assertEqual(old[key], new[key], (old["id"], key))
        self.assertEqual(before, (self.root / "config/CustomizeGeyser.json").read_bytes())
        local = first / "local/CustomizeGeyserComplete"
        self.assertEqual(75, len(list((local / "anim").rglob("*.*"))))
        self.assertFalse((local / "anim/assets/old_third_party").exists())
        self.assertEqual(
            (self.art / "build/runtime/anim/assets" / asset / (asset + ".png")).read_bytes(),
            (local / "anim/assets" / asset / (asset + ".png")).read_bytes())
        self.assertFalse(any(name in ("prototypes", "previews", "revisions")
                             for path in first.rglob("*") for name in path.relative_to(first).parts))
        self.assertTrue((local / "docs/licenses/CustomizeGeyser.LICENSE").is_file())
        self.assertEqual("pending-test", report["runtime_acceptance"])
        self.assertEqual(25, len(report["original_provenance_sha256"]))
        self.assertEqual(report["files"], self.build("payload-again")["files"])

    def test_incomplete_prototype_validation_cannot_be_released(self):
        self.validation["status"] = "incomplete"
        self.validation["sets"] = self.validation["sets"][:3]
        self.save_metadata()
        self.assert_refused_without_output("pipeline has not passed")

    def test_unverified_or_missing_provenance_report_cannot_be_released(self):
        report = self.validation["sets"][0]
        for field, value in (("provenance_verified", False), ("provenance_sha256", None)):
            with self.subTest(field=field):
                previous = report[field]
                report[field] = value
                self.save_metadata()
                self.assert_refused_without_output("provenance changed after validation")
                report[field] = previous

    def test_accepted_refinement_prompt_change_requires_revalidation(self):
        prompt, _ = self.add_reviewed_refinement()
        self.build("valid-refinement-payload")
        prompt.write_text("Changed accepted prompt", encoding="utf-8")
        self.assert_refused_without_output("provenance changed after validation")

    def test_missing_accepted_refinement_prompt_cannot_be_released(self):
        prompt, _ = self.add_reviewed_refinement()
        prompt.unlink()
        self.assert_refused_without_output("Missing provenance dependency")

    def test_changed_refinement_parent_cannot_be_released(self):
        _, parent = self.add_reviewed_refinement()
        parent.write_bytes(b"unreviewed replacement input")
        self.assert_refused_without_output("Refinement input source hash changed")

    def test_updated_secondary_reference_requires_fresh_validation(self):
        entry = self.provenance["sets"][0]
        references = []
        for role in ("silhouette", "style"):
            relative = "generated/reference-" + role + ".png"
            source = self.art / relative
            source.write_bytes(("reviewed " + role + " input").encode())
            references.append(dict(path=relative, sha256=BUILDER.sha256(source), role=role))
        entry["reference_sources"] = references
        self.save_provenance()
        provenance = self.inspect_provenance(self.art, self.manifest["sets"][0])
        self.assertTrue(provenance["verified"], provenance["error"])
        self.validation["sets"][0]["provenance_sha256"] = provenance["sha256"]
        self.save_metadata()
        self.build("valid-multiple-reference-payload")

        # A newly reviewed second input is individually valid, but cannot reuse
        # the previous complete animation validation for its old input chain.
        source = self.art / references[1]["path"]
        source.write_bytes(b"new reviewed style input")
        references[1]["sha256"] = BUILDER.sha256(source)
        self.save_provenance()
        changed = self.inspect_provenance(self.art, self.manifest["sets"][0])
        self.assertTrue(changed["verified"], changed["error"])
        self.assert_refused_without_output("provenance changed after validation")

    def test_missing_original_does_not_leave_partial_payload(self):
        self.manifest["sets"].pop()
        self.save_metadata()
        self.assert_refused_without_output("exactly the required 25")

    def test_missing_tracker_is_not_accepted_as_complete(self):
        self.validation["sets"][0]["clips"].remove("tracker")
        self.save_metadata()
        self.assert_refused_without_output("Incomplete animation lifecycle")

    def test_modified_resource_invalidates_prior_validation(self):
        entry = self.manifest["sets"][0]
        (self.art / "build/runtime/anim/assets" / entry["asset_name"] /
         (entry["asset_name"] + "_anim.bytes")).write_bytes(b"changed")
        self.assert_refused_without_output("Resource changed after validation")

    def test_modified_sheet_requires_revalidation(self):
        (self.art / self.manifest["sets"][0]["source"]).write_bytes(b"changed")
        self.assert_refused_without_output("Source sheet changed after validation")

    def test_diagnostic_output_cannot_be_released(self):
        self.validation["diagnostic"] = True
        self.save_metadata()
        self.assert_refused_without_output("Diagnostic placeholder")

    def test_modified_motion_spec_requires_revalidation(self):
        self.manifest["sets"][0]["visual_outlet"] = [0.1, 1.1]
        self.save_metadata()
        self.assert_refused_without_output("Animation specification changed")

    def test_modified_authoring_code_requires_revalidation(self):
        for filename in BUILDER.AUTHORING_FILES:
            with self.subTest(filename=filename):
                path = self.art / filename
                before = path.read_bytes()
                path.write_bytes(before + b"# changed\n")
                self.assert_refused_without_output("Animation authoring code changed")
                path.write_bytes(before)

    def test_manifest_cannot_read_outside_art_root(self):
        self.manifest["sets"][0]["source"] = "../config/CustomizeGeyser.json"
        self.save_metadata()
        self.assert_refused_without_output("escapes its source tree")

    def test_rebuild_cannot_leave_old_payload_assets(self):
        output = self.root / "payload"
        output.mkdir()
        sentinel = output / "old-animation.bytes"
        sentinel.write_bytes(b"retain until caller explicitly moves previous output")
        with self.assertRaisesRegex(BUILDER.BuildError, "Output already exists"):
            self.build()
        self.assertEqual(b"retain until caller explicitly moves previous output", sentinel.read_bytes())


if __name__ == "__main__":
    unittest.main()
