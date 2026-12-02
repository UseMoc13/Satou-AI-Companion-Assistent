import unittest
from satou.voice.capri_avatar_command_ace01 import recognize_window_action, valid_window_action


class GeometryIntentTests(unittest.TestCase):
    def test_moves(self):
        for direction, action in (("kiri", "left"), ("kanan", "right"), ("atas", "up"), ("bawah", "down")):
            self.assertEqual(recognize_window_action("Capri, geser jendela ke "+direction, explicit_voice=True),
                             "window:move-"+action+":current")

    def test_snap_and_center(self):
        self.assertEqual(recognize_window_action("snap kiri"), "window:snap-left:current")
        self.assertEqual(recognize_window_action("snap kanan"), "window:snap-right:current")
        self.assertEqual(recognize_window_action("tengahkan jendela"), "window:center:current")

    def test_resize(self):
        self.assertEqual(recognize_window_action("Capri, ubah ukuran jendela jadi 800 x 600", explicit_voice=True),
                         "window:resize-800x600:current")
        self.assertTrue(valid_window_action("window:resize-3840x2160:current"))
        for bad in ("resize-100x600", "resize-9999x600", "resize-800x0230", "resize-800x2200"):
            self.assertFalse(valid_window_action("window:"+bad+":current"))

    def test_rejections(self):
        for phrase in ("jangan geser jendela ke kiri", "geser jendela ke kiri?", "snap semua", "ubah ukuran jendela 800x600 lalu tutup"):
            self.assertIsNone(recognize_window_action(phrase))
        self.assertIsNone(recognize_window_action("geser jendela ke kiri", explicit_voice=True))
