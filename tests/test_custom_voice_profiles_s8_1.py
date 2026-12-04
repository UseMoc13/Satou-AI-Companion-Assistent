"""S8.1 local custom-voice configuration tests; no downloaded models or audio."""
from __future__ import annotations

import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
import os
from unittest.mock import Mock, patch

from satou.settings import Settings
from satou.voice.voice_profiles import selected_piper_model, validate_selected_voice
from satou.voice.voice_audition import audition
from satou.voice.tts import warmup_piper, speak


class CustomVoiceProfilesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.default_model = root / "default.onnx"
        self.custom_model = root / "custom.onnx"
        for path in (self.default_model, self.custom_model):
            path.write_bytes(b"test")
            Path(str(path) + ".json").write_text("{}", encoding="utf-8")
        self.settings = replace(
            Settings(), tts_backend="piper", piper_model=str(self.default_model),
            piper_custom_model=str(self.custom_model), voice_profile="default",
            tts_chunked=False, profile=False,
        )

    def test_default_selection_preserves_existing_model(self):
        self.assertTrue(os.path.samefile(selected_piper_model(self.settings), self.default_model))
        self.assertTrue(os.path.samefile(validate_selected_voice(self.settings), self.default_model))

    def test_custom_selection_uses_separate_model(self):
        selected = replace(self.settings, voice_profile="custom")
        self.assertTrue(os.path.samefile(selected_piper_model(selected), self.custom_model))
        self.assertTrue(os.path.samefile(validate_selected_voice(selected), self.custom_model))

    def test_custom_missing_never_falls_back_to_old_voice(self):
        selected = replace(self.settings, voice_profile="custom", piper_custom_model="")
        with self.assertRaises(ValueError):
            selected_piper_model(selected)

    def test_invalid_profile_refused(self):
        with self.assertRaises(ValueError):
            selected_piper_model(replace(self.settings, voice_profile="automagic"))

    def test_missing_custom_files_rejected_early(self):
        selected = replace(self.settings, voice_profile="custom", piper_custom_model="missing.onnx")
        with self.assertRaises(FileNotFoundError):
            validate_selected_voice(selected)

    def test_warmup_targets_selected_voice(self):
        selected = replace(self.settings, voice_profile="custom")
        with patch("satou.voice.piper_backend.PIPER_ENGINE.load", return_value=0.5) as load:
            self.assertEqual(warmup_piper(selected), 0.5)
        load.assert_called_once_with(str(self.custom_model))

    def test_audition_selects_custom_and_forces_offline_piper(self):
        with patch("satou.voice.voice_audition.speak", return_value="piper") as playback:
            elapsed = audition(self.settings, profile="custom", text="Halo Satou.")
        self.assertGreaterEqual(elapsed, 0)
        playback.assert_called_once()
        args = playback.call_args.args
        self.assertEqual(args[1].tts_backend, "piper")
        self.assertEqual(args[1].voice_profile, "custom")
        self.assertTrue(os.path.samefile(selected_piper_model(args[1]), self.custom_model))
        self.assertFalse(args[2].is_set())

    def test_audition_rejects_blank_and_oversized_text(self):
        with patch("satou.voice.voice_audition.speak") as playback:
            for phrase in ("", " " * 3, "x" * 241):
                with self.subTest(phrase=phrase[:15]):
                    with self.assertRaises(ValueError):
                        audition(self.settings, text=phrase)
            playback.assert_not_called()

    def test_audition_does_not_use_non_piper_backend(self):
        with patch("satou.voice.voice_audition.speak", return_value="edge"):
            with self.assertRaises(RuntimeError):
                audition(self.settings, profile="custom")

    def test_voice_switch_does_not_break_default_tts_cancel(self):
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(speak("Hello", replace(self.settings, voice_profile="custom"), cancel), "none")


if __name__ == "__main__":
    unittest.main()
