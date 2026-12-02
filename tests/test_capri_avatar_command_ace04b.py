import unittest

from satou.voice.capri_avatar_command_ace01 import (
    normalize_avatar_intent, recognize_possession, valid_possession
)


class TransferIntentTests(unittest.TestCase):
    def test_named_transfer(self):
        for phrase, expected in (
            ("Capri, pindah ke Firefox", "possess-app:firefox"),
            ("Tolong pindah ke aplikasi Notepad", "possess-app:notepad"),
            ("Capri, transfer ke chrome", "possess-app:chrome"),
        ):
            self.assertEqual(recognize_possession(normalize_avatar_intent(phrase)), expected)

    def test_previous(self):
        for phrase in ("Capri, kembali ke jendela sebelumnya", "kembali ke jendela sebelumnya",
                       "Capri, pindah ke jendela sebelumnya"):
            self.assertEqual(recognize_possession(normalize_avatar_intent(phrase)), "possess-previous")
        self.assertTrue(valid_possession("possess-previous"))

    def test_rejection(self):
        for phrase in ("Capri, pindah ke semua", "Capri, pindah ke taskmgr",
                       "Capri, pindah ke ../notepad", "Capri, pindah ke body",
                       "Capri, jangan pindah ke firefox", "Capri, pindah ke firefox?"):
            self.assertIsNone(recognize_possession(normalize_avatar_intent(phrase)), phrase)
