"""S15 C6.12: local fixed-template WAV cache; no personal transcript persistence.

Synthetic WAV data and no Supertonic, microphone, network or speaker needed.
"""
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice import supertonic_backend as st
from satou.voice.review_audio_cache import (
    template_cache_path, prune_template_cache, CACHE_LIMIT,
)


def settings(**overrides):
    data = dict(character_id="capri", tts_backend="supertonic",
                supertonic_voice="F1", supertonic_speed=1.05,
                supertonic_steps=8, supertonic_language="auto",
                supertonic_volume_gain=1.0, supertonic_progressive=False,
                language="id", supertonic_assets="private-assets")
    data.update(overrides)
    return SimpleNamespace(**data)


def make_wav(path):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x01" * 80)


class ReviewCacheTests(unittest.TestCase):
    def test_cache_key_tracks_voice_generation_parameters(self):
        one = template_cache_path("Aku kurang yakin, benar?", settings())
        self.assertIsNotNone(one)
        self.assertTrue(one.name.endswith(".wav"))
        self.assertNotIn("Aku", one.name)
        self.assertNotEqual(one, template_cache_path(
            "Aku kurang yakin, benar?", settings(supertonic_voice="F2")))
        self.assertNotEqual(one, template_cache_path(
            "Aku kurang yakin, benar?", settings(supertonic_speed=1.2)))
        self.assertNotEqual(one, template_cache_path(
            "Kalimat berbeda", settings()))
        self.assertIsNone(template_cache_path("personal", settings(character_id="satou")))
        self.assertIsNone(template_cache_path("personal", settings(tts_backend="edge")))

    def test_cache_hit_skips_synthesis_and_replays_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "known.wav"
            synth_calls, play_calls = [], []
            def synth(text, language, output, options, cancel):
                synth_calls.append(text)
                make_wav(output)
                return True
            def play(file, cancel, on_speaking=None):
                play_calls.append(file.read_bytes())
            with patch.object(st, "segment_languages", return_value=[("id", "Halo!")]), \
                 patch.object(st.WORKER, "synthesize", side_effect=synth):
                st.speak_supertonic("Halo!", settings(), threading.Event(),
                                   player=play, review_cache_path=path)
                self.assertTrue(path.exists())
                st.speak_supertonic("Halo!", settings(), threading.Event(),
                                   player=play, review_cache_path=path)
            self.assertEqual(len(synth_calls), 1)
            self.assertEqual(len(play_calls), 2)
            self.assertEqual(play_calls[0], play_calls[1])

    def test_corrupt_cache_is_regenerated(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.wav"
            path.write_bytes(b"bad" * 40)
            def synth(text, language, output, options, cancel):
                make_wav(output)
                return True
            with patch.object(st, "segment_languages", return_value=[("id", "Halo!")]), \
                 patch.object(st.WORKER, "synthesize", side_effect=synth) as mock:
                st.speak_supertonic("Halo!", settings(), threading.Event(),
                    player=lambda *_: None, review_cache_path=path)
                mock.assert_called_once()
            with wave.open(str(path), "rb") as audio:
                self.assertEqual(audio.getnchannels(), 1)

    def test_cancelled_synthesis_does_not_write_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cancel.wav"
            cancel = threading.Event()
            def synth(text, language, output, options, event):
                event.set()
                return False
            with patch.object(st, "segment_languages", return_value=[("id", "Halo!")]), \
                 patch.object(st.WORKER, "synthesize", side_effect=synth):
                st.speak_supertonic("Halo!", settings(), cancel,
                    player=lambda *_: self.fail("no playback"), review_cache_path=path)
            self.assertFalse(path.exists())

    def test_generic_tts_never_uses_persistent_review_cache(self):
        from satou.voice.tts import speak
        with tempfile.TemporaryDirectory() as folder, \
             patch("satou.voice.supertonic_backend.speak_supertonic") as synth, \
             patch("satou.voice.review_audio_cache.template_cache_root",
                   return_value=Path(folder)):
            speak("Ordinary private assistant answer", settings(),
                  threading.Event())
            self.assertIsNone(synth.call_args.kwargs["review_cache_path"])
            speak("Aku kurang yakin. Benar?", settings(),
                  threading.Event(), review_template=True)
            self.assertIsNotNone(synth.call_args.kwargs["review_cache_path"])
            self.assertEqual(list(Path(folder).glob("*.wav")), [])

    def test_bounded_eviction_only_touches_wav_files(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            for i in range(CACHE_LIMIT + 3):
                (directory / (str(i) + ".wav")).write_bytes(b"test")
            private = directory / "my-notes.txt"
            private.write_text("private")
            prune_template_cache(directory)
            self.assertEqual(len(list(directory.glob("*.wav"))), CACHE_LIMIT)
            self.assertEqual(private.read_text(), "private")


if __name__ == "__main__":
    unittest.main()
