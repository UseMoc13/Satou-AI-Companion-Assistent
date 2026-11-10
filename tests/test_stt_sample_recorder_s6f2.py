"""Offline, synthetic tests for safely recording an STT benchmark corpus."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from scripts.record_stt_sample import save_sample, validate_recording_request, main
from scripts.benchmark_stt_language import load_manifest


class LabeledCaptureTests(unittest.TestCase):
    PCM = b"\x00\x00\x10\x00" * 160

    def test_creates_valid_wav_and_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "audio_manifest.local.json"
            save_sample(manifest=manifest, audio_name="en_02.wav", reference="I'm playing Hollow Knight.",
                        category="en", samples=self.PCM)
            rows = load_manifest(manifest)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["category"], "en")
            self.assertEqual(rows[0]["reference"], "I'm playing Hollow Knight.")
            with wave.open(str(Path(root) / "en_02.wav"), "rb") as wav:
                self.assertEqual(wav.getframerate(), 16000)
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)

    def test_appends_without_overwriting_existing_files(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            save_sample(manifest=manifest, audio_name="id_02.wav", reference="Halo Satou",
                        category="id", samples=self.PCM)
            original = (Path(root) / "id_02.wav").read_bytes()
            with self.assertRaises(FileExistsError):
                save_sample(manifest=manifest, audio_name="id_02.wav", reference="Different",
                            category="en", samples=self.PCM)
            save_sample(manifest=manifest, audio_name="mixed_02.wav", reference="Aku belajar Python",
                        category="mixed", samples=self.PCM)
            self.assertEqual((Path(root) / "id_02.wav").read_bytes(), original)
            self.assertEqual(len(load_manifest(manifest)), 2)

    def test_rejects_bad_data_before_file_creation(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            for audio, reference, category, pcm in [
                ("../secret.wav", "halo", "id", self.PCM),
                ("bad.mp3", "halo", "id", self.PCM),
                ("en_02.wav", "", "en", self.PCM),
                ("en_02.wav", "hello", "th", self.PCM),
                ("en_02.wav", "hello", "en", b"\x00"),
            ]:
                with self.assertRaises(ValueError):
                    save_sample(manifest=manifest, audio_name=audio, reference=reference,
                                category=category, samples=pcm)
            self.assertFalse(manifest.exists())
            self.assertEqual(list(Path(root).iterdir()), [])

    def test_refuses_corrupt_existing_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            manifest.write_text('{"corrupted": true}', encoding="utf-8")
            with self.assertRaises(ValueError):
                save_sample(manifest=manifest, audio_name="id_02.wav", reference="Halo",
                            category="id", samples=self.PCM)
            self.assertFalse((Path(root) / "id_02.wav").exists())

    def test_windows_bom_manifest_can_be_appended(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            manifest.write_text(json.dumps([
                {"audio": "id_01.wav", "reference": "Halo", "category": "id"},
            ]), encoding="utf-8-sig")
            save_sample(manifest=manifest, audio_name="id_02.wav", reference="Aku belajar Python",
                        category="id", samples=self.PCM)
            self.assertEqual(len(json.loads(manifest.read_text(encoding="utf-8"))), 2)
            self.assertFalse(manifest.read_bytes().startswith(b"\\xef\\xbb\\xbf"))

    def test_duplicate_manifest_is_rejected_before_microphone(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            manifest.write_text(json.dumps([
                {"audio": "id_02.wav", "reference": "Halo", "category": "id"},
            ]), encoding="utf-8-sig")
            with patch("scripts.record_stt_sample.record_pcm") as record:
                with self.assertRaises(SystemExit):
                    main(["--manifest", str(manifest), "--audio", "id_02.wav",
                          "--category", "id", "--reference", "Halo"])
                record.assert_not_called()
            self.assertFalse((Path(root) / "id_02.wav").exists())

    def test_preserves_existing_template_entries(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            manifest.write_text(json.dumps([
                {"audio": "id_01.wav", "reference": "Halo Satou", "category": "id"},
            ]), encoding="utf-8")
            save_sample(manifest=manifest, audio_name="id_02.wav", reference="Ini sampel kedua",
                        category="id", samples=self.PCM)
            self.assertEqual([x["audio"] for x in json.loads(manifest.read_text())],
                             ["id_01.wav", "id_02.wav"])


if __name__ == "__main__":
    unittest.main()
