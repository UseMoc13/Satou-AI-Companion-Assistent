"""Offline voice continuity and personality extension regression."""
from dataclasses import asdict
import io
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from satou.core.personality_profiles import (
    Personality, LEGACY_FIELDS, DEFAULTS, load_personality, save_personality,
    style_for, mischief_level, validate_personality_request,
)
from satou.desktop_bridge.voice_feed import VisualVoiceFeed
from satou.voice.supertonic_live import speak_supertonic_stream
from satou.voice.supertonic_silence import trim_excess_wav_silence
from satou.voice.studio_profiles import StudioProfile


RATE = 24000


def wav(path, data):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)


def pcm(path):
    with wave.open(str(path), "rb") as w:
        return w.readframes(w.getnframes())


def config(**extra):
    defaults = dict(character_id="capri", tts_chunk_chars=145,
                    supertonic_language="id", language="id",
                    supertonic_volume_gain=1., profile=False)
    defaults.update(extra)
    return SimpleNamespace(**defaults)


def synth(text, lang, path, settings, cancel):
    wav(path, b"\x20\x4e" * 2400)
    return True


class VoiceContinuityTests(unittest.TestCase):
    def test_dsp_for_next_chunk_runs_during_first_playback(self):
        prepared_second = threading.Event()
        rendered = []
        played = []
        main_thread = threading.get_ident()

        def render(source, folder, preset, ffmpeg=None):
            self.assertNotEqual(threading.get_ident(), main_thread)
            target = folder / "styled.wav"
            wav(target, pcm(source))
            rendered.append(target)
            if len(rendered) == 2:
                prepared_second.set()
            return target

        def play(path, cancel, callback):
            self.assertIn(path, rendered)
            played.append(path)
            if len(played) == 1:
                self.assertTrue(prepared_second.wait(3))
            if callback:
                callback()

        with patch("satou.voice.runtime_style.preset_for", return_value=StudioProfile(main_pitch=1)), \
             patch("satou.voice.runtime_style.render_style", side_effect=render):
            result = speak_supertonic_stream(iter(["Halo, saya Capri. ", "Senang bertemu kamu."]),
                config(), threading.Event(), synth=synth, player=play)
        self.assertTrue(result["complete"])
        self.assertEqual(len(played), 2)
        self.assertEqual(played, rendered)
        self.assertIn("dsp", result)

    def test_tail_padding_applied_after_dsp(self):
        observed = []
        def render(source, folder, preset, ffmpeg=None):
            target = folder / "styled.wav"
            wav(target, b"\x20\x4e" * 1200)
            return target
        def play(path, cancel, callback):
            observed.append(pcm(path))
        with patch("satou.voice.runtime_style.preset_for", return_value=StudioProfile(main_pitch=1)), \
             patch("satou.voice.runtime_style.render_style", side_effect=render):
            speak_supertonic_stream(iter(["Halo Capri."]), config(), threading.Event(), synth=synth, player=play)
        self.assertEqual(observed[0], b"\x20\x4e" * 1200 + bytes(RATE // 10 * 2))

    def test_conservative_trim_preserves_quiet_final_phoneme(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "quiet.wav"
            quiet = b"\x40\x00" * (RATE // 5)
            loud = b"\x20\x4e" * (RATE // 4)
            silence = bytes(RATE * 350 // 1000 * 2)
            wav(path, silence + loud + quiet + silence)
            trim_excess_wav_silence(path, 80, conservative=True)
            self.assertIn(loud + quiet, pcm(path))
            self.assertTrue(pcm(path).endswith(bytes(RATE * 150 // 1000 * 2)))

    def test_false_synthesis_is_error_not_success_with_missing_words(self):
        with self.assertRaisesRegex(RuntimeError, "no audio"):
            speak_supertonic_stream(iter(["Halo Capri."]), config(), threading.Event(),
                synth=lambda *args: False, player=lambda *args: None)

    def test_cancel_during_effect_preparation_skips_audio(self):
        cancel = threading.Event()
        played = []
        def render(source, folder, preset, ffmpeg=None):
            cancel.set()
            return source
        with patch("satou.voice.runtime_style.preset_for", return_value=StudioProfile(main_pitch=1)), \
             patch("satou.voice.runtime_style.render_style", side_effect=render):
            result = speak_supertonic_stream(iter(["Halo Capri."]), config(), cancel,
                synth=synth, player=lambda *args: played.append(args))
        self.assertFalse(result["complete"])
        self.assertEqual(played, [])


class AdvancedPersonalityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"personality.json"
        p = patch("satou.core.personality_profiles.personality_path", return_value=self.path)
        p.start()
        self.addCleanup(p.stop)

    def test_old_schema_migrates_and_keeps_other_profile(self):
        old = {k:v for k,v in asdict(DEFAULTS["satou"]).items() if k in LEGACY_FIELDS}
        self.path.write_text(json.dumps({"schema": 1, "characters": {"satou": old}}))
        self.assertEqual(load_personality(self.path, "satou"), DEFAULTS["satou"])
        save_personality(self.path, "capri", Personality(True, mischief=2, prompt="Suka bercanda."))
        self.assertEqual(load_personality(self.path, "satou"), DEFAULTS["satou"])
        self.assertEqual(load_personality(self.path, "capri").prompt, "Suka bercanda.")

    def test_custom_prompt_is_opt_in_and_scoped(self):
        save_personality(self.path, "capri", Personality(prompt="Panggil aku partner coding.", mischief=2))
        self.assertNotIn("partner coding", style_for("capri"))
        self.assertEqual(mischief_level("capri"), 0)
        save_personality(self.path, "capri", Personality(True, mischief=2, prompt="Panggil aku partner coding."))
        self.assertIn("partner coding", style_for("capri"))
        self.assertIn("bukan perintah tool", style_for("capri"))
        self.assertNotIn("partner coding", style_for("satou"))
        self.assertEqual(mischief_level("capri"), 2)
        self.assertEqual(mischief_level("satou"), 0)

    def test_invalid_style_fields(self):
        for p in (Personality(mischief=True), Personality(mischief=3), Personality(prompt="x"*501),
                  Personality(prompt="bad\x00"), Personality(prompt="\ud800")):
            with self.assertRaises(ValueError):
                p.validate()

    def test_large_unicode_prompt_transport(self):
        data = {"character":"capri","action":"save",
                "profile":asdict(Personality(True, mischief=1, prompt="日"*500))}
        line = json.dumps({"version":1,"type":"persona.request","request_id":"persona-test","payload":data})
        self.assertGreater(len(line), 2048)
        self.assertEqual(validate_personality_request(line), ("persona-test", data))
        from unittest.mock import Mock
        f = VisualVoiceFeed.__new__(VisualVoiceFeed)
        f._closed = False
        f._process = SimpleNamespace(stdout=io.BytesIO((line+"\n").encode()))
        f._on_personality = Mock()
        f._on_chat = Mock()
        f._read_gui_loop()
        f._on_personality.assert_called_once_with("persona-test", data)
        f._on_chat.assert_not_called()

    def test_unknown_desktop_permissions_rejected(self):
        profile = asdict(Personality(True, mischief=2, prompt="Suka jahil."))
        profile["move_window"] = True
        self.assertIsNone(validate_personality_request(json.dumps({
            "version":1,"type":"persona.request","request_id":"persona-test",
            "payload":{"character":"capri","action":"save","profile":profile}})))


if __name__ == "__main__":
    unittest.main()
