"""Workshop packaging boundaries using the existing synthetic resource fixture.

Runtime bootstrap behavior is exercised separately by the C# fixture tests.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import unittest
import zlib


REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("workshop_builder", REPO / "build_workshop.py")
WORKSHOP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WORKSHOP)


class WorkshopPackageTests(unittest.TestCase):
    def setUp(self):
        from test_build_payload import PayloadTests
        self.fixture = PayloadTests(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root, self.art, self.patch = self.fixture.root, self.fixture.art, self.fixture.patch
        self.output = self.root / "workshop-upload"
        shutil.copytree(REPO / "workshop", self.root / "workshop")
        self.profile_path = self.root / "config/workshop-release.json"
        self.profile = WORKSHOP.read_json(self.profile_path)
        self.profile.update(version="1.0.36.8", title=WORKSHOP.LEGACY_TITLE,
                            dlc_audit_status="verified-local-data", required_dlc_ids=["EXPANSION1_ID"])
        self.save_profile()
        (self.root / "workshop/title.txt").write_text(WORKSHOP.LEGACY_TITLE + "\n", encoding="utf-8")
        self.patch_report = {
            "schema_version": 1, "status": "passed", "version": "1.0.36.8",
            "source_dll_sha256": WORKSHOP.read_json(self.root / "config/release.json")["source_dll_sha256"],
            "assertions": {"bootstrap_before_config": True, "active_dlc_conflicts_before_write": True,
                           "source_identity_preserved": True, "dormancy_schedule_registered": True},
            "files": {name: WORKSHOP.sha256(self.patch / name) for name in WORKSHOP.DLL_NAMES},
        }
        self.save_patch_report()
        self.preview = self.root / "workshop/test-preview.png"
        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
        self.preview.write_bytes(b"\x89PNG\r\n\x1a\n" +
                                 chunk(b"IHDR", struct.pack(">IIBBBBB", 128, 128, 8, 2, 0, 0, 0)) +
                                 chunk(b"IDAT", zlib.compress((b"\0" + b"\x10\x20\x30" * 128) * 128)) +
                                 chunk(b"IEND", b""))

    def save_profile(self):
        self.profile_path.write_bytes(WORKSHOP.json_bytes(self.profile))

    def save_patch_report(self):
        (self.patch / "workshop-patch-validation.json").write_bytes(WORKSHOP.json_bytes(self.patch_report))

    def build(self):
        return WORKSHOP.build(self.root, self.art, self.patch, self.output, self.preview)

    def refused(self, text):
        with self.assertRaisesRegex(WORKSHOP.BuildError, text):
            self.build()
        self.assertFalse(self.output.exists())

    def test_exact_runtime_layout_keeps_defaults_and_page_assets_separate(self):
        # Unlisted files alongside build inputs must never become upload content.
        (self.patch / "Assembly-CSharp.dll").write_bytes(b"game DLL must be excluded")
        (self.root / "workshop/mods.json").write_bytes(b"personal activation")
        before = {p: p.read_bytes() for p in (self.root / "config/release.json", self.root / "config/CustomizeGeyser.json")}
        report = self.build()
        self.assertEqual(report["content_files"], 93)
        self.assertEqual(report["preview_dimensions"], [128, 128])
        self.assertFalse(report["installed"])
        self.assertFalse(report["uploaded"])
        content = self.output / "content"
        self.assertTrue((content / "defaults/CustomizeGeyser.json").is_file())
        self.assertFalse((content / "CustomizeGeyser.json").exists())
        self.assertFalse((content / "preview.png").exists())
        self.assertFalse((content / "mods.json").exists())
        self.assertFalse((content / "Assembly-CSharp.dll").exists())
        metadata = (content / "mod_info.yaml").read_bytes()
        self.assertFalse(metadata.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b'version: 1.0.36.8', metadata)
        title = "自定义间歇泉 - 模型修改增强版"
        mod = (content / "mod.yaml").read_text(encoding="utf-8").splitlines()
        self.assertIn(f'title: "{title}"', mod)
        self.assertIn("staticID: CustomizeGeyser", mod)
        self.assertEqual((self.output / "title.txt").read_text(encoding="utf-8").strip(), title)
        self.assertIn(b'requiredDlcIds: ["EXPANSION1_ID"]', metadata)
        self.assertNotIn(b"supportedContent", metadata)
        self.assertTrue((content / "docs/licenses/CustomizeGeyser.LICENSE").is_file())
        self.assertTrue((content / "WORKSHOP-README.txt").is_file())
        for path, data in before.items():
            self.assertEqual(path.read_bytes(), data)
        for relative, digest in report["files"].items():
            self.assertEqual(WORKSHOP.sha256(self.output / relative), digest)

    def test_bootstrap_default_and_migration_manifest_share_exact_config(self):
        self.build()
        content = self.output / "content"
        default_path = content / "defaults/CustomizeGeyser.json"
        manifest = WORKSHOP.read_json(content / "defaults/workshop-manifest.json")
        self.assertEqual(manifest["default_config_sha256"], hashlib.sha256(default_path.read_bytes()).hexdigest())
        self.assertEqual(manifest["package_version"], "1.0.36.8")
        final = {row["id"]: row for row in WORKSHOP.read_json(default_path)["Geysers"]}
        baseline = {row["id"]: row for row in self.fixture.baseline["Geysers"]}
        self.assertEqual(set(final), set(baseline))
        self.assertEqual(len(manifest["animation_migrations"]), 25)
        for key, row in final.items():
            self.assertEqual({k: v for k, v in row.items() if k != "anim"},
                             {k: v for k, v in baseline[key].items() if k != "anim"})
            if key in manifest["animation_migrations"]:
                self.assertEqual(manifest["animation_migrations"][key], [baseline[key]["anim"]])
                self.assertEqual(row["anim"], "oni_original_" + key + "_kanim")

    def test_legacy_dlls_without_early_bootstrap_proof_are_rejected(self):
        for name in ("bootstrap_before_config", "active_dlc_conflicts_before_write", "source_identity_preserved"):
            with self.subTest(assertion=name):
                self.patch_report["assertions"][name] = False
                self.save_patch_report()
                self.refused("early-bootstrap validation")
                self.patch_report["assertions"][name] = True
        (self.patch / "workshop-patch-validation.json").unlink()
        self.refused("Cannot read")

    def test_unverified_dormancy_schedule_is_rejected(self):
        self.patch_report["assertions"].pop("dormancy_schedule_registered")
        self.save_patch_report()
        self.refused("dormancy scheduling validation")

    def test_bilingual_patch_requires_species_strings_validation(self):
        self.patch_report["version"] = WORKSHOP.BILINGUAL_VERSIONS[-1]
        self.patch_report["assertions"]["expanded_runtime_registered"] = True
        self.save_patch_report()
        with self.assertRaisesRegex(WORKSHOP.BuildError, "bilingual strings validation"):
            WORKSHOP.verify_patch(self.patch, self.patch_report["source_dll_sha256"], WORKSHOP.BILINGUAL_VERSIONS[-1])

    def test_dll_modified_after_validation_is_rejected(self):
        (self.patch / "CustomizeGeyser.dll").write_bytes(b"MZ wrong assembly")
        self.refused("changed after validation")

    def test_wrong_source_identity_or_extra_assembly_report_is_rejected(self):
        saved = copy.deepcopy(self.patch_report)
        self.patch_report["source_dll_sha256"] = "0" * 64
        self.save_patch_report()
        self.refused("early-bootstrap validation")
        self.patch_report = saved
        self.patch_report["files"]["Assembly-CSharp.dll"] = "0" * 64
        self.save_patch_report()
        self.refused("exactly the two runtime assemblies")

    def test_dlc_audit_pending_or_invalid_profile_is_refused(self):
        self.profile["dlc_audit_status"] = "pending"
        self.save_profile()
        self.refused("dependency audit is not complete")
        self.profile["dlc_audit_status"] = "verified-local-data"
        self.profile["forbidden_dlc_ids"] = ["EXPANSION1_ID"]
        self.save_profile()
        self.refused("contradict")
        self.profile["forbidden_dlc_ids"] = []
        self.profile["required_dlc_ids"] = ["../save_files"]
        self.save_profile()
        self.refused("Invalid Workshop required")
        for ids in ([], ["DLC2_ID"], ["EXPANSION1_ID", "DLC2_ID"]):
            with self.subTest(required_dlc_ids=ids):
                self.profile["required_dlc_ids"] = ids
                self.save_profile()
                self.refused("reviewed full-51 resource audit")

    def test_missing_or_corrupt_preview_leaves_no_upload_directory(self):
        good = self.preview.read_bytes()
        self.preview.write_bytes(good[:-8])
        self.refused("truncated|incomplete")
        self.preview.unlink()
        self.refused("Missing or empty")

    def test_existing_directory_is_not_overwritten(self):
        self.output.mkdir()
        sentinel = self.output / "keep.bin"
        sentinel.write_bytes(b"old reviewed upload")
        with self.assertRaisesRegex(WORKSHOP.BuildError, "Output already exists"):
            self.build()
        self.assertEqual(sentinel.read_bytes(), b"old reviewed upload")

    def test_real_cover_jpeg_dimensions_are_readable(self):
        # Header parsing is sufficient here; parent visually reviews real artwork.
        jpeg = REPO / "workshop/preview.jpg"
        if not jpeg.exists():
            self.skipTest("Parent artwork has not arrived yet")
        self.assertEqual(WORKSHOP.preview_size(jpeg), (1254, 1254))


if __name__ == "__main__":
    unittest.main()
