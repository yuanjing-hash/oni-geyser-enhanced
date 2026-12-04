"""Copy-package boundary tests; fixtures never touch the installed game."""
import importlib.util
import json
from pathlib import Path
import shutil
import unittest


REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_manual_patch", REPO / "build_manual_patch.py")
MANUAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MANUAL)


class ManualPatchTests(unittest.TestCase):
    def setUp(self):
        # Reuse the existing 51/25/26 synthetic payload fixture instead of
        # inventing a second resource-validation representation.
        from test_build_payload import PayloadTests
        self.fixture = PayloadTests(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.fixture.build("payload")
        self.payload, self.output = self.root / "payload", self.root / "manual-patch"
        version = MANUAL.read_json(self.root / "config/release.json")["version"]
        for path in ("package/使用说明.txt", "docs/GEYSERS.md", "docs/VALIDATION.md", f"docs/RELEASE-{version}.md"):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("isolated copy-package document\n", encoding="utf-8")

    def stage(self):
        return MANUAL.stage(self.root, self.payload, self.output)

    def refused(self, message):
        with self.assertRaisesRegex(MANUAL.BuildError, message):
            self.stage()
        self.assertFalse(self.output.exists())

    def test_exact_copy_preserves_other_mods_activation_and_saves(self):
        report = self.stage()
        self.assertEqual(report["title"], "模型修改增强版")
        self.assertEqual(report["data_files"], 90)
        self.assertEqual(len(report["files"]), 95)
        self.assertFalse((self.output / "mods/mods.json").exists())
        self.assertFalse(any(p.suffix.lower() in {".cmd", ".ps1", ".exe", ".sav", ".log"}
                             for p in self.output.rglob("*") if p.is_file()))
        host = self.root / "copy-fixture"
        preserved = {"mods/mods.json": b"existing activation",
                     "mods/local/Unrelated/data.txt": b"unrelated mod",
                     "save_files/colony.sav": b"later save"}
        for relative, content in preserved.items():
            path = host / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        # This is the documented folder merge, restricted to a disposable tree.
        shutil.copytree(self.output / "mods", host / "mods", dirs_exist_ok=True)
        for relative, digest in report["files"].items():
            if relative.startswith("mods/"):
                self.assertEqual(MANUAL.sha256(host / relative), digest)
        for relative, content in preserved.items():
            self.assertEqual((host / relative).read_bytes(), content)
        self.assertIn('title: "模型修改增强版"', (host / "mods/local/CustomizeGeyserComplete/mod.yaml").read_text(encoding="utf-8"))

    def test_existing_destination_is_preserved(self):
        self.output.mkdir()
        sentinel = self.output / "keep.txt"
        sentinel.write_bytes(b"keep")
        with self.assertRaisesRegex(MANUAL.BuildError, "Output already exists"):
            self.stage()
        self.assertEqual(sentinel.read_bytes(), b"keep")

    def test_extra_payload_file_is_refused(self):
        (self.payload / "mods.json").write_text("{}", encoding="utf-8")
        self.refused("missing or unlisted")

    def test_extra_manifest_path_is_refused(self):
        path = self.payload / "build-manifest.json"
        report = MANUAL.read_json(path)
        report["files"]["../mods.json"] = "0" * 64
        path.write_text(json.dumps(report), encoding="utf-8")
        self.refused("exact 90-file allowlist")

    def test_changed_payload_hash_is_refused(self):
        (self.payload / "CustomizeGeyser.json").write_bytes(b"modified configuration")
        self.refused("Payload hash mismatch")

    def test_missing_catalog_leaves_no_output(self):
        (self.root / "docs/GEYSERS.md").unlink()
        self.refused("Missing or empty required file")


if __name__ == "__main__":
    unittest.main()
