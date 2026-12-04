import unittest
from satou.voice.capri_avatar_command_ace01 import command_addressed, resolve_avatar_intent


class AddressedCommandTests(unittest.TestCase):
    def test_address(self):
        for text in ("Capri, joget", "CAPRI joget", "Capri,joget"):
            self.assertTrue(command_addressed(text))
        for text in ("Capricorn joget", "joget", "Capri,", "Capri,\njoget"):
            self.assertFalse(command_addressed(text))

    def test_resolve(self):
        for phrase, expected in (("Capri, joget", "dance"), ("Capri, tersenyumlah", "face-smile"),
                                 ("Capri, masuk ke notepad", "possess-app:notepad"),
                                 ("Capri, geser ke kiri", "window:move-left:current")):
            self.assertEqual(resolve_avatar_intent(phrase), expected)

    def test_detection_is_not_dispatch(self):
        for text in ("tolong joget", "geser ke kiri", "masuk ke notepad"):
            self.assertIsNone(resolve_avatar_intent(text))
            self.assertIsNotNone(resolve_avatar_intent(text, detect_only=True))

    def test_rejections(self):
        for text in ("Capri, jangan joget", "Capri, tolong joget?", "Capri, halo", "Capri,\njoget"):
            self.assertIsNone(resolve_avatar_intent(text))
