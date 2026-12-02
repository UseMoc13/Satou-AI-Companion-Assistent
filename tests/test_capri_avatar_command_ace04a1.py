import re
import unittest
from pathlib import Path
from satou.voice.capri_avatar_command_ace01 import (
    normalize_avatar_intent, recognize, recognize_face, recognize_plan,
    recognize_possession, _NATURAL_ALIASES
)


class NaturalAvatarIntentTests(unittest.TestCase):
    def test_body_and_face(self):
        for phrase, action in (("Tolong joget dong", "dance"),
                               ("Capri, istirahat dulu", "sleep"),
                               ("Capri, tampilkan tubuhmu", "body"),
                               ("Ubah ke mode face", "face")):
            self.assertEqual(recognize(normalize_avatar_intent(phrase)), action)
        self.assertEqual(recognize_face(normalize_avatar_intent("Capri, tersenyumlah")), "face-smile")
        self.assertEqual(recognize_face(normalize_avatar_intent("Coba buat wajah marah")), "face-angry")

    def test_possession(self):
        for phrase, action in (("Tolong masuk ke aplikasi Firefox", "possess-app:firefox"),
                               ("Capri, possess Notepad", "possess-app:notepad"),
                               ("Capri, jadi possessed", "possess-list"),
                               ("pilih nomor dua", "possess-index:2")):
            self.assertEqual(recognize_possession(normalize_avatar_intent(phrase)), action)

    def test_sequence_and_rejection(self):
        self.assertEqual(recognize_plan(normalize_avatar_intent("Coba loncat tiga kali")), "plan:hop,0;hop,0;hop,0")
        for phrase in ("3", "menari", "Capri, jangan menari", "Capri, rasuki firefox?",
                       "Tolong rasuki semua", "2 tambah 3"):
            text = normalize_avatar_intent(phrase)
            self.assertFalse(recognize(text) or recognize_face(text) or recognize_plan(text) or recognize_possession(text), phrase)

    def test_desktop_alias_parity(self):
        source = (Path(__file__).resolve().parents[1] /
                  "apps/satou-desktop/CapriAceNaturalPolicy.cs").read_text(encoding="utf-8")
        mapped = dict(re.findall(r'^\s*\["([^"]+)"\]="([^"]+)",?$', source, flags=re.M))
        self.assertEqual(mapped, _NATURAL_ALIASES)


if __name__ == "__main__":
    unittest.main()
