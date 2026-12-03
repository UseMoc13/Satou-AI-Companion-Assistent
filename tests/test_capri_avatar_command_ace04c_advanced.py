import unittest
from satou.voice.capri_avatar_command_ace01 import resolve_avatar_intent, valid_window_action, recognize_window_action


class AdvancedWindowTests(unittest.TestCase):
    def test_focus_status(self):
        self.assertEqual(resolve_avatar_intent("Capri fokuskan jendela"), "window:focus:current")
        self.assertEqual(resolve_avatar_intent("Capri, status jendela possession"), "window:window-status:current")

    def test_layouts(self):
        for phrase, action in (("penuhi area kerja monitor", "fit"), ("layout kiri atas", "top-left"),
                               ("snap kanan atas", "top-right"), ("layout kiri bawah", "bottom-left"),
                               ("snap kanan bawah", "bottom-right")):
            self.assertEqual(resolve_avatar_intent("Capri, " + phrase), "window:layout-" + action + ":current")

    def test_undo(self):
        self.assertEqual(resolve_avatar_intent("Capri, undo layout jendela"), "window:undo-geometry:current")
        self.assertEqual(resolve_avatar_intent("Capri kembalikan layout sebelumnya"), "window:undo-geometry:current")

    def test_rejections(self):
        for action in ("focus", "window-status", "undo-geometry", "layout-fit", "layout-top-left"):
            self.assertFalse(valid_window_action("window:" + action + ":notepad"))
        self.assertFalse(valid_window_action("window:layout-random:current"))
        for phrase in ("Capri, jangan fokuskan jendela", "Capri, fokuskan jendela?",
                       "Capri, layout kanan atas lalu tutup"):
            self.assertIsNone(recognize_window_action(phrase, explicit_voice=True))
        self.assertIsNone(resolve_avatar_intent("fokuskan jendela"))
