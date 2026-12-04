"""S8.3 regression test: the opt-in backend must not alter Piper defaults."""
import threading
import unittest
from dataclasses import replace
from unittest.mock import patch

from satou.settings import Settings
from satou.voice.tts import speak, tts_backend


class SupertonicIntegrationTests(unittest.TestCase):
    def test_backend_explicit(self):
        self.assertEqual(tts_backend("supertonic", None), "supertonic")

    def test_cancel_has_no_side_effect(self):
        cancel = threading.Event()
        cancel.set()
        with patch("satou.voice.supertonic_backend.speak_supertonic") as worker:
            self.assertEqual(speak("Halo", replace(Settings(), tts_backend="supertonic"), cancel), "none")
            worker.assert_not_called()

    def test_explicit_routing(self):
        settings = replace(Settings(), tts_backend="supertonic", profile=False)
        with patch("satou.voice.supertonic_backend.speak_supertonic") as worker:
            self.assertEqual(speak("Halo Satou", settings, threading.Event()), "supertonic")
        worker.assert_called_once()
        self.assertEqual(worker.call_args.args[0], "Halo Satou")

    def test_unknown_backend_rejected(self):
        with self.assertRaises(ValueError):
            tts_backend("magic", None)


if __name__ == "__main__":
    unittest.main()
