import json
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch, call

import numpy as np

from satou.voice.hybrid_backend import plan, speak_hybrid
from satou.voice.runtime_style import preset_for, voice_settings, styled_player
from satou.voice.studio_profiles import StudioProfile, load_profile, save_profile
from satou.voice.tts import tts_backend, speak
from satou.voice.voice_effects import effects


class MultilingualVoiceTests(unittest.TestCase):
    def test_indonesian_and_english(self):
        self.assertEqual(plan("Selamat pagi. How are you today? Apa kabar?"), [
            ("supertonic", "id", "Selamat pagi."),
            ("kokoro", "en", "How are you today?"),
            ("supertonic", "id", "Apa kabar?")])

    def test_mixed_and_unknown_default_id(self):
        self.assertEqual(plan("Saya mau play the game. RTX 3050.")[0][1], "id")
        self.assertEqual(plan("How are you? RTX 3050.")[-1][1], "id")
        self.assertEqual(plan("Hello!")[0][1], "en")

    def test_manual_language_override(self):
        self.assertEqual(plan("Apa kabar?", "en")[0][0], "kokoro")
        self.assertEqual(plan("How are you?", "id")[0][0], "supertonic")
        with self.assertRaises(ValueError):
            plan("Halo", "bad")

    def test_bounded_chunks(self):
        chunks = plan("x" * 600)
        self.assertEqual(sum(len(p) for _, _, p in chunks), 600)
        self.assertTrue(all(len(p) <= 145 for _, _, p in chunks))

    def test_hybrid_dispatch(self):
        self.assertEqual(tts_backend("hybrid", ""), "hybrid")
        with patch("satou.voice.hybrid_backend.speak_hybrid") as run:
            self.assertEqual(speak("Halo.", SimpleNamespace(tts_backend="hybrid", piper_model=""),
                                   threading.Event()), "hybrid")
        run.assert_called_once()

    def test_same_capri_preset(self):
        settings = SimpleNamespace(voice_studio_enabled=True, voice_studio_character="satou")
        with patch("satou.voice.studio_profiles.load_profile", return_value=StudioProfile()) as load:
            preset_for(settings, "hybrid")
        self.assertEqual(load.call_args.args[1], "capri")

    def test_voice_overlay_preserves_settings(self):
        base = SimpleNamespace(supertonic_voice="F1", kokoro_speaker=53, enable_cloud=False)
        result = voice_settings(base, StudioProfile(supertonic_voice="F3", kokoro_speaker=6))
        self.assertEqual((result.supertonic_voice, result.kokoro_speaker), ("F3", 6))
        self.assertFalse(result.enable_cloud)
        self.assertEqual(base.supertonic_voice, "F1")
        self.assertIs(voice_settings(base, StudioProfile()), base)

    def test_presets_migrate_old_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.json"
            path.write_text(json.dumps({"schema": 1, "characters": {"capri": {"main_pitch": 1}}}))
            old = load_profile(path, "capri")
            self.assertEqual((old.main_pitch, old.robot, old.glitch, old.kokoro_speaker), (1, 0, 0, -1))
            new = StudioProfile(robot=20, glitch=15, supertonic_voice="F2", kokoro_speaker=53)
            save_profile(path, "capri", new)
            self.assertEqual(load_profile(path, "capri"), new)

    def test_reject_invalid_new_fields(self):
        for p in (StudioProfile(robot=101), StudioProfile(glitch=-1),
                  StudioProfile(robot=True), StudioProfile(supertonic_voice="F6"),
                  StudioProfile(kokoro_speaker=999)):
            with self.assertRaises(ValueError):
                p.validate()

    def test_robot_and_glitch_off_identity(self):
        x = np.array([-.95, 0., .99])
        np.testing.assert_array_equal(effects(x, 24000), x)

    def test_digital_effects_deterministic_and_bounded(self):
        rate = 24000
        x = .6 * np.sin(2 * np.pi * 220 * np.arange(rate * 3) / rate)
        for robot, glitch in ((100, 0), (0, 100), (50, 70)):
            y = effects(x, rate, robot, glitch)
            self.assertEqual(len(x), len(y))
            self.assertLessEqual(np.max(np.abs(y)), .945 + 1e-9)
            self.assertFalse(np.array_equal(x, y))
            np.testing.assert_array_equal(y, effects(x, rate, robot, glitch))
        self.assertTrue(np.all(effects(np.zeros(rate), rate, 100, 100) == 0))

    def test_effect_only_preset_not_bypassed(self):
        player = Mock(return_value=1)
        with patch("satou.voice.runtime_style.render_style", return_value=Path("fx.wav")) as render:
            play = styled_player(None, "hybrid", player, preset=StudioProfile(robot=10))
            play(Path("dry.wav"), threading.Event())
        render.assert_called_once()
        self.assertEqual(player.call_args.args[0], Path("fx.wav"))

    def test_hybrid_order_and_single_speaking_callback(self):
        player, callback = Mock(), Mock()
        player.side_effect = lambda path, cancel, cb: cb() if cb else None
        with patch("satou.voice.kokoro_backend.WORKER.synthesize", return_value=True) as ko, \
             patch("satou.voice.supertonic_backend.WORKER.synthesize", return_value=True) as st, \
             patch("satou.voice.supertonic_backend._boost_wav"):
            speak_hybrid("Halo, apa kabar? How are you? Selamat pagi.",
                         SimpleNamespace(), threading.Event(), callback, player,
                         preset=StudioProfile(supertonic_voice="F2", kokoro_speaker=6))
        self.assertEqual(st.call_count, 2)
        self.assertEqual(ko.call_count, 1)
        self.assertEqual(st.call_args.args[1], "id")
        self.assertEqual(st.call_args.args[3].supertonic_voice, "F2")
        self.assertEqual(ko.call_args.args[2].kokoro_speaker, 6)
        self.assertEqual(player.call_count, 3)
        callback.assert_called_once()

    def test_local_fallback_only_unspoken_english(self):
        player = Mock()
        with patch("satou.voice.kokoro_backend.WORKER.synthesize", side_effect=RuntimeError("unavailable")) as ko, \
             patch("satou.voice.supertonic_backend.WORKER.synthesize", return_value=True) as st, \
             patch("satou.voice.supertonic_backend._boost_wav"):
            speak_hybrid("How are you? Hello there. Selamat pagi.", SimpleNamespace(),
                         threading.Event(), player=player, preset=StudioProfile())
        self.assertEqual(ko.call_count, 1)
        self.assertEqual([c.args[1] for c in st.call_args_list], ["en", "en", "id"])
        self.assertEqual(player.call_count, 3)

    def test_playback_error_no_fallback_or_replay(self):
        with patch("satou.voice.kokoro_backend.WORKER.synthesize", return_value=True), \
             patch("satou.voice.supertonic_backend.WORKER.synthesize") as st:
            player = Mock(side_effect=RuntimeError("audio device"))
            with self.assertRaises(RuntimeError):
                speak_hybrid("How are you?", SimpleNamespace(), threading.Event(),
                             player=player, preset=StudioProfile())
        st.assert_not_called()
        player.assert_called_once()

    def test_cancel_stops_remaining_phrases(self):
        cancel = threading.Event()
        with patch("satou.voice.kokoro_backend.WORKER.synthesize", return_value=True) as ko, \
             patch("satou.voice.supertonic_backend.WORKER.synthesize") as st:
            speak_hybrid("How are you? Selamat pagi.", SimpleNamespace(), cancel,
                         player=lambda *a: cancel.set(), preset=StudioProfile())
        ko.assert_called_once()
        st.assert_not_called()


if __name__ == "__main__":
    unittest.main()
