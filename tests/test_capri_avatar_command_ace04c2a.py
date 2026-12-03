import unittest
from satou.voice.capri_avatar_command_ace01 import recognize_window_action, valid_window_action, resolve_avatar_intent


class MultiMonitorTests(unittest.TestCase):
    def test_list(self):
        self.assertEqual(resolve_avatar_intent("Capri, daftar monitor possession"), "window:monitor-list:current")

    def test_number(self):
        for n in (1, 2, 16):
            self.assertEqual(resolve_avatar_intent(f"Capri pindahkan jendela ke monitor {n}"), f"window:monitor-{n}:current")

    def test_primary(self):
        self.assertEqual(recognize_window_action("Capri, geser jendela ke monitor utama", explicit_voice=True),
                         "window:monitor-primary:current")

    def test_rejections(self):
        for phrase in ("Capri, pindahkan jendela ke monitor 0", "Capri, pindahkan jendela ke monitor 17",
                       "Capri, pindahkan jendela ke monitor 02", "Capri, pindahkan jendela ke monitor 2?",
                       "Capri, jangan pindahkan jendela ke monitor 2", "Capri, pindahkan jendela ke monitor 2 lalu tutup"):
            self.assertIsNone(recognize_window_action(phrase, explicit_voice=True))
        self.assertIsNone(resolve_avatar_intent("pindahkan jendela ke monitor 2"))
        for wire in ("window:monitor-02:current", "window:monitor-17:current", "window:monitor-2:firefox",
                     "window:monitor-list:firefox"):
            self.assertFalse(valid_window_action(wire))
