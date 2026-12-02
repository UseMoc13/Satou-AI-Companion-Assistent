"""Local voice grammar and .NET catalog parity; no audio or OS side effects."""
import re
import unittest
from pathlib import Path

from satou.voice.capri_avatar_command_ace01 import ACTIONS, ALIASES, recognize


class CapriAvatarCommandTests(unittest.TestCase):
    def test_catalog_count(self):
        self.assertEqual(len(ACTIONS), 22)
        self.assertEqual(len(ALIASES), 53)

    def test_all_aliases(self):
        for phrase, action in ALIASES.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(recognize("Capri, " + phrase + "."), action)
                self.assertEqual(recognize("CAPRI " + phrase.upper()), action)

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
