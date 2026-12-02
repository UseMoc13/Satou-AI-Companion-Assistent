import unittest

from satou.voice.capri_avatar_command_ace01 import recognize_plan, valid_action


class CapriBodyPlanTests(unittest.TestCase):
    def test_repeat_and_sequence(self):
        self.assertEqual(recognize_plan("Capri, lompat tiga kali"),
                         "plan:hop,0;hop,0;hop,0")
        self.assertEqual(recognize_plan("Capri, lompat dua kali lalu duduk di taskbar"),
                         "plan:hop,0;hop,0;perch-taskbar,0")

    def test_timed_pose(self):
        self.assertEqual(recognize_plan("Capri, menari selama 5 detik lalu berdiri"),
                         "plan:dance,5;idle,0")
        self.assertEqual(recognize_plan("Capri, tidur selama 15 detik lalu bangun"),
                         "plan:sleep,15;wake,0")

    def test_targets(self):
        for text, action in (("duduk di jendela ini", "perch-target"),
                             ("berbaring di jendela ini", "lay-target"),
                             ("sini dekat mouse", "cursor")):
            with self.subTest(text=text):
                self.assertEqual(recognize_plan("Capri, "+text), "plan:"+action+",0")

    def test_reject(self):
        for text in ("menari", "jangan lompat tiga kali", "lompat tiga kali?",
                     "lompat enam kali", "menari tiga kali", "menari selama 16 detik",
                     "tidur selama 0 detik", "lompat selama 5 detik",
                     "lompat lima kali lalu lompat lima kali",
                     "lompat lalu jadi face", "lompat lalu tutup semua jendela"):
            with self.subTest(text=text):
                self.assertIsNone(recognize_plan("Capri, "+text))

    def test_wire_validation(self):
        for wire in ("dance", "plan:hop,0;dance,3", "plan:perch-target,0",
                     "plan:lay-target,0", "plan:cursor,0"):
            self.assertTrue(valid_action(wire), wire)
        for wire in ("plan:possess,0", "plan:hop,10", "plan:dance,16",
                     "plan:hop,0;", "plan:hop,000", "plan:hop,-1",
                     "plan:"+";".join(["hop,0"]*9)):
            self.assertFalse(valid_action(wire), wire)


if __name__ == "__main__":
    unittest.main()
