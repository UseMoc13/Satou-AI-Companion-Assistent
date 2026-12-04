import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from satou.voice import audio_bank_manager as bank
from satou.voice.studio_control import validate_studio_request
import json


class AudioBankTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.entry = "ace:" + "a" * 64
        self.path = self.root / "ace-v1" / ("a" * 64 + ".wav")
        self.path.parent.mkdir()
        with wave.open(str(self.path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 1600)

    def test_review_and_delete(self):
        with patch.object(bank, "current_entries", return_value={self.entry: ("attached", "Fixed phrase")}):
            rows = bank.list_entries(None, 0, self.root)
        self.assertEqual(rows["total"], 1)
        self.assertEqual(rows["entries"][0]["duration_ms"], 100)
        self.assertTrue(rows["entries"][0]["current"])
        bank.delete_entry(self.entry, self.root)
        self.assertFalse(self.path.exists())

    def test_corrupt_and_unknown(self):
        self.path.write_bytes(b"broken")
        with patch.object(bank, "current_entries", return_value={}):
            row = bank.list_entries(None, 0, self.root)["entries"][0]
        self.assertIsNone(row["duration_ms"])
        self.assertFalse(row["current"])

    def test_scope_and_traversal(self):
        other = self.root / "unrelated.wav"
        other.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            bank.delete_entry("../unrelated.wav", self.root)
        with self.assertRaises(ValueError):
            bank.delete_entry("ciae:" + "a" * 64, self.root)
        self.assertTrue(other.exists())

    def test_packet_schema(self):
        def packet(payload):
            return json.dumps({"version": 1, "type": "studio.request",
                               "request_id": "studio-test", "payload": payload})
        self.assertIsNotNone(validate_studio_request(packet({"action": "bank-play", "character": "capri", "entry": self.entry})))
        for payload in [
            {"action": "bank-delete", "character": "satou", "entry": self.entry},
            {"action": "bank-play", "character": "capri", "entry": "../a.wav"},
            {"action": "bank-list", "character": "capri", "offset": True},
            {"action": "bank-list", "character": "capri", "offset": 0, "path": "x"},
        ]:
            self.assertIsNone(validate_studio_request(packet(payload)))

    def test_truncated_wav(self):
        self.path.write_bytes(self.path.read_bytes()[:-100])
        self.assertIsNone(bank.wav_duration(self.path))


if __name__ == "__main__":
    unittest.main()
