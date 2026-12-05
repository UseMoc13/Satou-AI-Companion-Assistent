"""Local voice grammar and .NET catalog parity; no audio or OS side effects."""
import re
import unittest
from pathlib import Path

from satou.voice.capri_avatar_command_ace01 import (
    ACTIONS, ALIASES, recognize, recognize_living_control, valid_action,
)


class CapriAvatarCommandTests(unittest.TestCase):
    def test_catalog_count(self):
        self.assertEqual(len(ACTIONS), 22)
        self.assertEqual(len(ALIASES), 53)

    def test_all_aliases(self):
        for phrase, action in ALIASES.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(recognize("Capri, " + phrase + "."), action)
                self.assertEqual(recognize("CAPRI " + phrase.upper()), action)

    def test_living_silence_and_resume_grammar(self):
        cases = {
            "Capri, tolong diam 30 detik": "living-pause:30",
            "Capri tolong diam selama 5 menit.": "living-pause:300",
            "Capri, jangan bicara 2 jam": "living-pause:7200",
            "Capri, bicara lagi dalam 3 menit": "living-delay:180",
            "Capri, kamu bisa berbicara lagi dalam 10 detik": "living-delay:10",
            "Capri, kamu bisa berbicara lagi 5 menit lagi": "living-delay:300",
            "Capri, kamu bisa berbicara 2 menit lagi": "living-delay:120",
            "Capri, kamu bisa berbicara sekarang": "living-resume",
            "Capri, kamu bisa berbicara lagi sekarang": "living-resume",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                actual = recognize_living_control(text)
                self.assertEqual(actual, expected)
                self.assertTrue(valid_action(actual))

    def test_living_control_bounds_and_addressing(self):
        for text in (
            "tolong diam 5 menit",
            "Capri, diam 0 detik",
            "Capri, diam 25 jam",
            "Capri, diam 100000 menit",
            "Capri, bicara lagi dalam 0 menit",
            "Capri, diam 5 menit\\n",
            "Capri, tolong diam",
        ):
            with self.subTest(text=text):
                self.assertIsNone(recognize_living_control(text))
        for wire in ("living-pause:0", "living-delay:86401", "living-pause:1:2",
                     "living-pause:-1", "living-pause:999999"):
            self.assertFalse(valid_action(wire))

    def test_reject_noncommands(self):
        for phrase in ("menari", "Capri, jangan menari", "Capri, menari?",
                       "Capri, menari lalu tidur", "Capri, tutup semua jendela",
                       "/avatar dance", "Capri, menari\n", "Capri, " + "a"*161):
            with self.subTest(phrase=phrase):
                self.assertIsNone(recognize(phrase))

    def test_exact_desktop_catalog_parity(self):
        source = (Path(__file__).resolve().parents[1] /
                  "apps/satou-desktop/CapriAvatarCommandPolicy.cs").read_text(encoding="utf-8")
        entries = re.findall(
            r'new\("([^"]+)","[^"]+",CapriAvatarCommandMode\.\w+,new\[\]\{([^}]+)\}\)',
            source)
        mapped = {alias: action for action, aliases in entries
                  for alias in re.findall(r'"([^"]+)"', aliases)}
        self.assertEqual(len(entries), len(ACTIONS))
        self.assertEqual(mapped, ALIASES)


if __name__ == "__main__":
    unittest.main()
