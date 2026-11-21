"""S11-B: offline demo sprites and fail-closed manifest checks, no Pillow/.NET."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from satou.desktop_bridge.sprite_manifest import (
    SpriteManifestError, png_dimensions, validate_sprite_manifest,
)
from scripts.generate_avatar_demo_s11b import generate


class AvatarSpriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="satou_avatar_test_")
        cls.folder = Path(cls.temp.name) / "chibi"
        cls.full = Path(cls.temp.name) / "full"
        cls.generated = generate(cls.folder)
        generate(cls.full, mode="full")
        cls.original = (cls.folder / "manifest.json").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def tearDown(self):
        (self.folder / "manifest.json").write_text(
            self.original, encoding="utf-8",
        )

    def manifest(self):
        return json.loads(self.original)

    def save(self, manifest):
        (self.folder / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8",
        )

    def test_original_demo_validated_with_five_animation_states(self):
        got = validate_sprite_manifest(self.folder)
        self.assertEqual(got["frame_width"], 160)
        self.assertEqual(got["frame_height"], 200)
        self.assertEqual(set(got["animations"]), {
            "idle", "recording", "processing", "confirming", "speaking",
        })
        self.assertEqual(png_dimensions(self.folder / "idle.png"), (640, 200))

    def test_full_mode_is_independently_larger_asset(self):
        got = validate_sprite_manifest(self.full)
        self.assertEqual((got["frame_width"], got["frame_height"]),
                         (320, 400))
        self.assertEqual(png_dimensions(self.full / "speaking.png"),
                         (1280, 400))

    def test_gen_does_not_overwrite_user_files(self):
        with self.assertRaises(FileExistsError):
            generate(self.folder)

    def test_optional_states_fallback_to_idle_allowed(self):
        data = self.manifest()
        data["animations"] = {"idle": data["animations"]["idle"]}
        self.save(data)
        self.assertEqual(len(validate_sprite_manifest(self.folder)["animations"]), 1)

    def test_unknown_states_and_fields_rejected(self):
        for injection in (
            lambda x: x["animations"].update({"tool.execute": x["animations"]["idle"]}),
            lambda x: x.update({"script": "open_app"}),
            lambda x: x["animations"]["idle"].update({"command": "delete"}),
        ):
            data = self.manifest()
            injection(data)
            self.save(data)
            with self.subTest(injection=str(injection)), self.assertRaises(SpriteManifestError):
                validate_sprite_manifest(self.folder)

    def test_traversal_and_url_files_rejected(self):
        for filename in ("../secret.png", "C:\\private\\file.png",
                         "https://site.invalid/image.png", "idle.jpg", "a/b.png"):
            data = self.manifest()
            data["animations"]["idle"]["file"] = filename
            self.save(data)
            with self.subTest(file=filename), self.assertRaises(SpriteManifestError):
                validate_sprite_manifest(self.folder)

    def test_boolean_negative_or_oversized_numbers_rejected(self):
        for key, value in (
            ("frames", True), ("frames", 0), ("frames", 100),
            ("fps", False), ("fps", -3), ("fps", 60),
        ):
            data = self.manifest()
            data["animations"]["idle"][key] = value
            self.save(data)
            with self.subTest(key=key, value=value), self.assertRaises(SpriteManifestError):
                validate_sprite_manifest(self.folder)

    def test_png_geometry_mismatch_rejected(self):
        data = self.manifest()
        data["animations"]["idle"]["frames"] = 3
        self.save(data)
        with self.assertRaises(SpriteManifestError):
            validate_sprite_manifest(self.folder)

    def test_manifest_invalid_version_and_anchor_rejected(self):
        for field, value in (("schema_version", 2), ("anchor_x", -1),
                             ("anchor_y", 1000), ("frame_width", True)):
            data = self.manifest()
            data[field] = value
            self.save(data)
            with self.subTest(field=field), self.assertRaises(SpriteManifestError):
                validate_sprite_manifest(self.folder)

    def test_oversized_manifest_rejected_before_parsing(self):
        (self.folder / "manifest.json").write_text(" " * 20_000, encoding="utf-8")
        with self.assertRaises(SpriteManifestError):
            validate_sprite_manifest(self.folder)

    def test_corrupt_png_header_rejected(self):
        image = self.folder / "idle.png"
        original = image.read_bytes()
        try:
            image.write_bytes(b"not a PNG" * 8)
            with self.assertRaises(SpriteManifestError):
                validate_sprite_manifest(self.folder)
        finally:
            image.write_bytes(original)

    def test_corrupt_json_rejected(self):
        (self.folder / "manifest.json").write_text("{bad", encoding="utf-8")
        with self.assertRaises(SpriteManifestError):
            validate_sprite_manifest(self.folder)


if __name__ == "__main__":
    unittest.main()
