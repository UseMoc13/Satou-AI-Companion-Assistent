"""Search and bounded cue-generation protocol for Capri's local Audio Bank."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice import audio_bank_manager as bank


class AudioBankSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "ace-v1").mkdir()
        self.settings = SimpleNamespace(character_id="capri", tts_backend="supertonic")
        self.ace_chatter = "a" * 64
        self.ace_talk = "b" * 64
        self.ciae = "c" * 64
        (self.root / "ace-v1" / (self.ace_chatter + ".wav")).write_bytes(b"not-a-wav")
        (self.root / "ace-v1" / (self.ace_talk + ".wav")).write_bytes(b"not-a-wav")
        (self.root / (self.ciae + ".wav")).write_bytes(b"not-a-wav")
        self.known = {
            "ace:" + self.ace_chatter: ("living-chatter-tease", "Heh, kamu serius banget."),
            "ace:" + self.ace_talk: ("living-talk-a", "Hei, mau ngobrol sebentar?"),
            "ciae:" + self.ciae: ("action", "Notepad sudah terbuka."),
        }

    def test_search_matches_phrase_and_cue_case_insensitively(self):
        with patch.object(bank, "current_entries", return_value=self.known):
            result = bank.list_entries(self.settings, 0, self.root, query="SERius", kind="ace")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["entries"][0]["cue"], "living-chatter-tease")
        self.assertEqual(result["query"], "SERius")
        self.assertEqual(result["kind"], "ace")

    def test_category_and_pagination_apply_after_search(self):
        with patch.object(bank, "current_entries", return_value=self.known):
            ace = bank.list_entries(self.settings, 0, self.root, kind="ace")
            ciae = bank.list_entries(self.settings, 0, self.root, kind="ciae")
            page = bank.list_entries(self.settings, 1, self.root, kind="ace")
        self.assertEqual(ace["total"], 2)
        self.assertEqual(ciae["total"], 1)
        self.assertEqual(page["total"], 2)
        self.assertEqual(len(page["entries"]), 1)

    def test_list_request_accepts_only_bounded_search_fields(self):
        base = {"action": "bank-list", "character": "capri", "offset": 0}
        self.assertTrue(bank.valid_payload({**base, "query": "idle chatter", "kind": "ace"}))
        self.assertTrue(bank.valid_payload(base))
        for extra in ({"query": "x" * 121}, {"query": "bad\nquery"},
                      {"kind": "../ace"}, {"query": []}):
            self.assertFalse(bank.valid_payload({**base, **extra}))

    def test_generate_request_accepts_only_finite_dialogue_cue(self):
        self.assertTrue(bank.valid_payload({
            "action": "bank-generate", "character": "capri",
            "cue": "living-chatter-tease",
        }))
        self.assertFalse(bank.valid_payload({
            "action": "bank-generate", "character": "capri",
            "cue": "../../outside.wav",
        }))
        self.assertFalse(bank.valid_payload({
            "action": "bank-generate", "character": "capri",
            "cue": "living-chatter-tease", "path": "anything",
        }))


if __name__ == "__main__":
    unittest.main()
