import unittest

from satou.voice.capri_avatar_command_ace01 import recognize_possession, valid_action


class PossessionCommandTests(unittest.TestCase):
    def test_named(self):
        for text, name in (("Firefox", "firefox"), ("notepad.exe", "notepad"),
                           ("Google Chrome", "chrome"), ("Microsoft Edge", "msedge"),
                           ("File Explorer", "explorer"), ("Kalkulator", "calculatorapp"),
                           ("Visual Studio Code", "code")):
            self.assertEqual(recognize_possession("Capri, rasuki "+text+"."), "possess-app:"+name)

    def test_context(self):
        self.assertEqual(recognize_possession("Capri, daftar jendela"), "possess-list")
        self.assertEqual(recognize_possession("Capri, rasuki jendela aktif"), "possess-active")
        self.assertEqual(recognize_possession("Capri, rasuki nomor 2"), "possess-index:2")

    def test_rejection(self):
        for text in ("rasuki firefox", "Capri, jangan rasuki firefox", "Capri, rasuki firefox?",
                     "Capri, rasuki semua", "Capri, rasuki firefox lalu notepad",
                     "Capri, rasuki jendela ini", "Capri, rasuki taskmgr"):
            self.assertIsNone(recognize_possession(text))

    def test_wire(self):
        for wire in ("possess-list", "possess-active", "possess-app:firefox", "possess-index:64"):
            self.assertTrue(valid_action(wire))
        for wire in ("possess-app:../notepad", "possess-app:firefox.exe", "possess-index:0",
                     "possess-index:65", "possess-index:001", "possess-app:taskmgr"):
            self.assertFalse(valid_action(wire))


if __name__ == "__main__":
    unittest.main()
