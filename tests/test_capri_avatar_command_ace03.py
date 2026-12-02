import re
import unittest
from pathlib import Path

from satou.voice.capri_avatar_command_ace01 import FACE_ALIASES, FACE_ACTIONS, recognize_face, valid_action


class FaceCommandTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(FACE_ACTIONS), 27)
        self.assertEqual(len(FACE_ALIASES), 42)

    def test_aliases(self):
        for alias, action in FACE_ALIASES.items():
            with self.subTest(alias=alias):
                self.assertEqual(recognize_face("Capri, "+alias+"."), action)
                self.assertTrue(valid_action(action))

    def test_rejection(self):
        for phrase in ("senyum", "Capri, jangan senyum", "Capri, senyum?",
                       "Capri, senyum lalu tidur", "/avatar face-smile", "Capri, senyum\n"):
            self.assertIsNone(recognize_face(phrase))
        self.assertFalse(valid_action("face-unknown"))
        self.assertFalse(valid_action("plan:face-smile,0"))

    def test_desktop_parity(self):
        source = (Path(__file__).resolve().parents[1] /
                  "apps/satou-desktop/CapriAceFacePolicy.cs").read_text(encoding="utf-8")
        entries = re.findall(r'new\("(face-[^"]+)","[^"]*","[^"]*","[^"]*","[^"]*",\d+,new\[\]\{([^}]+)\}\)', source)
        mapped = {alias: action for action, aliases in entries
                  for alias in re.findall(r'"([^"]+)"', aliases)}
        self.assertEqual(len(entries), 27)
        self.assertEqual(mapped, FACE_ALIASES)


if __name__ == "__main__":
    unittest.main()
