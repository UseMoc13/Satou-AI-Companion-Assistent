import unittest

from satou.voice.capri_avatar_command_ace01 import (
    normalize_avatar_intent, recognize_possession, recognize_window_action, valid_action
)


class PossessedWindowIntentTests(unittest.TestCase):
    def test_possession_shorthand(self):
        for phrase in ("tolong masuk ke firefox", "masuk ke Firefox", "Capri, masuk ke firefox"):
            self.assertEqual(recognize_possession(normalize_avatar_intent(phrase)), "possess-app:firefox")

    def test_contextual_actions(self):
        for phrase, expected in (
            ("perbesar", "window:maximize:current"),
            ("kecilkan jendelanya", "window:minimize:current"),
            ("kembalikan ukuran", "window:restore:current"),
            ("tutup", "window:close:current"),
            ("perbesar notepad", "window:maximize:notepad"),
            ("tutup notpad", "window:close:notepad"),
            ("Capri, tolong kecilkan jendelanya dong.", "window:minimize:current"),
        ):
            self.assertEqual(recognize_window_action(phrase), expected)
            self.assertTrue(valid_action(expected))

    def test_rejections(self):
        for phrase in ("jangan tutup", "perbesar?", "perbesar teks di notepad",
                       "tutup semua jendela", "tutup semua", "tutup notepad lalu firefox"):
            self.assertIsNone(recognize_window_action(phrase), phrase)
        for wire in ("window:kill:current", "window:close:../notepad",
                     "window:close:taskmgr", "window:close:notpad"):
            self.assertFalse(valid_action(wire), wire)

    def test_reviewed_voice_scope(self):
        self.assertIsNone(recognize_window_action("tutup notepad", explicit_voice=True))
        self.assertIsNone(recognize_window_action("perbesar", explicit_voice=True))
        self.assertEqual(recognize_window_action("Capri, perbesar", explicit_voice=True),
                         "window:maximize:current")
        self.assertEqual(recognize_window_action("tutup jendela yang kamu rasuki", explicit_voice=True),
                         "window:close:current")


if __name__ == "__main__":
    unittest.main()
