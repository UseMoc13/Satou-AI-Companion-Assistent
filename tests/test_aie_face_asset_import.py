import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from aie_face_asset_audit import EXPECTED, PREFIX
from aie_face_asset_import import RELATIVE, install


def header(name):
    h = 339 if name.startswith("mouth_") else 341
    # Header-only fixture, not a renderable PNG.
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">IIBB", 1024, h, 8, 6) + b"\x00" * 7


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / RELATIVE
        self.source = self.base / "source" / "capri_sprites_eyemouth.zip"
        self.source.parent.mkdir(parents=True)
        self.target = self.base / "face-v1"

    def archive(self, missing=None, extra=False):
        with ZipFile(self.source, "w") as z:
            for name in EXPECTED - {missing}:
                z.writestr(PREFIX + name, header(name))
            if extra:
                z.writestr("../unexpected.txt", b"test")

    def test_install_exact_inventory_and_no_body_changes(self):
        self.archive()
        body = self.base.parent / "body-sentinel"
        body.write_bytes(b"unchanged")
        status, catalog = install(self.root)
        self.assertEqual(status, "installed")
        self.assertEqual(len(list(self.target.iterdir())), 53)
        self.assertEqual(body.read_bytes(), b"unchanged")
        self.assertEqual(json.loads((self.target / "manifest.json").read_text()), catalog)
        self.assertEqual(catalog["assets"]["eyes_default.png"]["sha256"],
                         hashlib.sha256(header("eyes_default.png")).hexdigest())

    def test_repeat_is_idempotent(self):
        self.archive()
        install(self.root)
        self.assertEqual(install(self.root)[0], "already_installed")

    def test_tampered_existing_never_overwritten(self):
        self.archive()
        install(self.root)
        target = self.target / "eyes_default.png"
        target.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            install(self.root)
        self.assertEqual(target.read_bytes(), b"tampered")

    def test_incomplete_archive_leaves_no_target(self):
        self.archive(missing="eyes_default.png")
        with self.assertRaises(ValueError):
            install(self.root)
        self.assertFalse(self.target.exists())

    def test_unexpected_archive_member_rejected(self):
        self.archive(extra=True)
        with self.assertRaises(ValueError):
            install(self.root)
        self.assertFalse(self.target.exists())

    def test_extra_existing_file_rejected(self):
        self.archive()
        install(self.root)
        (self.target / "extra.txt").write_text("keep")
        with self.assertRaises(ValueError):
            install(self.root)
        self.assertTrue((self.target / "extra.txt").exists())


if __name__ == "__main__":
    unittest.main()
