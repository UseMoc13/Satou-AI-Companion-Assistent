"""Offline tests for Capri visual importer (no network access)."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.import_capri_visual_assets import clean_source, copy_files, validate_catalog, REPOS


class CapriVisualImportTests(unittest.TestCase):
    def test_repositories_are_explicitly_pinned(self):
        self.assertEqual(set(REPOS), {"capri-desktop", "CapriCore"})
        self.assertTrue(all(len(sha) == 40 for _, sha, _ in REPOS.values()))

    def make_catalog(self, root: Path, mutate: bool = False) -> None:
        cases = [
            ("assets/capri/sprites/v1/runtime-sprite-set.json",
             "assets/capri/sprites/v1/capri-neutral.png", "sprites", "capri-neutral.png"),
            ("assets/capri/sprites/poses-v2/runtime-poses.json",
             "assets/capri/sprites/poses-v2/PNG/capri-dock-left.png",
             "sprites", "capri-dock-left.png"),
            ("assets/capri/intro-v1/runtime-intro.json",
             "assets/capri/intro-v1/PNG/01-signal.png",
             "frames", "PNG/01-signal.png"),
        ]
        for index, (manifest, image, group, name) in enumerate(cases):
            file = root / image
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes([index]) * 40)
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            if mutate and index == 1:
                digest = "0" * 64
            catalog = root / manifest
            catalog.parent.mkdir(parents=True, exist_ok=True)
            catalog.write_text(json.dumps({
                "schemaVersion": 2 if index == 0 else 1,
                group: [{"file": name, "sha256": digest}]
            }), encoding="utf-8")

    def test_verify_all_catalog_hashes_without_network(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root)
            self.assertEqual(validate_catalog(root), (1, 1, 1))

    def test_expression_schema_v1_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root)
            path = root / "assets/capri/sprites/v1/runtime-sprite-set.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["schemaVersion"] = 1
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "expected schemaVersion=2"):
                validate_catalog(root)

    def test_pose_schema_v2_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root)
            path = root / "assets/capri/sprites/poses-v2/runtime-poses.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["schemaVersion"] = 2
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "expected schemaVersion=1"):
                validate_catalog(root)

    def test_intro_schema_v2_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root)
            path = root / "assets/capri/intro-v1/runtime-intro.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["schemaVersion"] = 2
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "expected schemaVersion=1"):
                validate_catalog(root)

    def test_corrupted_pose_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root, mutate=True)
            with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                validate_catalog(root)

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_catalog(root)
            path = root / "assets/capri/intro-v1/runtime-intro.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["frames"][0]["file"] = "../outside.png"
            path.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Unsafe catalog filename"):
                validate_catalog(root)

    def test_copy_only_images_and_safe_json(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            destination = Path(temp) / "destination"
            sub = source / "assets/sprites"
            sub.mkdir(parents=True)
            (sub / "idle.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 40)
            (sub / "guide.json").write_text("{}", encoding="utf-8")
            (sub / "run.exe").write_bytes(b"not to be copied")
            budget = [0, 0]
            copy_files(source, destination, "assets/sprites", budget)
            self.assertEqual(budget[1], 2)
            self.assertTrue((destination / "assets/sprites/idle.png").is_file())
            self.assertFalse((destination / "assets/sprites/run.exe").exists())

    def test_source_must_be_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "fake"
            file.write_text("x")
            with self.assertRaises(RuntimeError):
                clean_source(file)


if __name__ == "__main__":
    unittest.main()
