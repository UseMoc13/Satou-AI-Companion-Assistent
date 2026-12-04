"""S15 C6.12: fixed-only local audio cache; no cloud or physical speakers."""
from __future__ import annotations

from pathlib import Path
import tempfile
import threading
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.audio_cache_store import valid_wav, store_if_valid
from satou.voice.confirmation_cache import (
    cache_path_for, spoken_parts, speak_capri_review,
)


def settings(**changes):
    data = dict(
        character_id="capri", tts_backend="supertonic",
        supertonic_voice="F1", supertonic_language="auto",
        supertonic_steps=8, supertonic_speed=1.05,
        supertonic_volume_gain=1.0, supertonic_progressive=True,
        supertonic_source="source-A", supertonic_assets="assets-A",
        language="id", profile=False, voice_profile="default",
        voice_studio_enabled=False,
    )
    data.update(changes)
    return SimpleNamespace(**data)


def make_wav(path):
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(b"\x01\x00" * 1600)


class ConfirmationCacheTests(unittest.TestCase):
    def test_key_changes_with_voice_settings_and_studio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            phrase = "Aku kurang yakin nih, choom. Cek kalimatnya, ya."
            original = cache_path_for(phrase, settings(), None, root=root)
            self.assertEqual(original, cache_path_for(
                phrase, settings(), None, root=root))
            self.assertNotEqual(original, cache_path_for(
                phrase, settings(supertonic_voice="F2"), None, root=root))
            self.assertNotEqual(original, cache_path_for(
                phrase, settings(supertonic_steps=12), None, root=root))
            self.assertNotEqual(original, cache_path_for(
                phrase, settings(), ("studio changed",), root=root))
            self.assertEqual(original.parent, root)
            self.assertNotIn("choom", original.name)

    def test_cache_disabled_for_other_modes_and_invalid_phrases(self):
        self.assertIsNone(cache_path_for("Short", settings(), None))
        self.assertIsNone(cache_path_for(
            "Review phrase normally spoken.", settings(character_id="satou"), None))
        self.assertIsNone(cache_path_for(
            "Review phrase normally spoken.", settings(tts_backend="windows"), None))
        self.assertIsNone(cache_path_for(
            "Review phrase\nprivate content", settings(), None))

    def test_default_capri_has_29_nonrepeating_review_variants(self):
        from satou.voice.confirmation_style import review_message
        from satou.core.personality_profiles import DEFAULTS
        # Default Capri has personality disabled and uses the playful branch.
        with patch("satou.voice.confirmation_style.load_personality",
                   return_value=DEFAULTS["capri"]):
            categories = {
                "uncertain": [review_message("capri", "uncertain", "x", i)
                              for i in range(13)],
                "empty": [review_message("capri", "empty", "", i)
                          for i in range(8)],
                "correction": [review_message("capri", "correction", "x", i)
                               for i in range(8)],
            }
        self.assertEqual(len(set(sum(categories.values(), []))), 29)
        for values in categories.values():
            self.assertEqual(len(set(values)), len(values))
            self.assertNotEqual(values[-1], values[0])

    def test_static_phrase_and_dynamic_transcript_are_separate(self):
        phrase = "Hmm, kayaknya ada yang miss. Maksudmu seperti ini?"
        fixed, dynamic = spoken_parts(phrase, "Sebutkan data")
        self.assertEqual(fixed, phrase)
        self.assertIn("Sebutkan data", dynamic)
        with patch("satou.voice.tts.speak") as speak, \
             patch("satou.voice.confirmation_cache.cache_path_for",
                   return_value=Path("/tmp/fixed-cache-only.wav")):
            speak_capri_review(phrase, "Sebutkan data", settings(), threading.Event())
        self.assertEqual(speak.call_count, 2)
        self.assertEqual(speak.call_args_list[0].args[0], phrase)
        self.assertEqual(speak.call_args_list[0].kwargs["cache_path"],
                         Path("/tmp/fixed-cache-only.wav"))
        self.assertNotIn("cache_path", speak.call_args_list[1].kwargs)
        self.assertIn("Sebutkan data", speak.call_args_list[1].args[0])

    def test_cancellation_prevents_dynamic_speech(self):
        cancel = threading.Event()
        def stop_after_first(*args, **kwargs):
            cancel.set()
        with patch("satou.voice.tts.speak", side_effect=stop_after_first) as speak, \
             patch("satou.voice.confirmation_cache.cache_path_for",
                   return_value=None):
            speak_capri_review("Aku mungkin salah dengar.", "Rahasia", settings(), cancel)
        speak.assert_called_once()

    def test_cache_hit_skips_supertonic_and_voice_studio(self):
        from satou.voice.tts import speak
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.wav"
            created = []
            played = []
            def fake_synth(text, cfg, cancel, *, on_speaking=None,
                           player=None, progressive_override=None):
                self.assertIs(progressive_override, False)
                source = Path(directory) / "synth.wav"
                make_wav(source)
                created.append(text)
                player(source, cancel, on_speaking)
            with patch("satou.voice.supertonic_backend.speak_supertonic",
                       side_effect=fake_synth), \
                 patch("satou.voice.tts._play_file",
                       side_effect=lambda path, *_: played.append(str(path)) or 0.0):
                text = "Aku sepertinya salah dengar... yang ini benar?"
                self.assertEqual(speak(text, settings(), threading.Event(),
                                       cache_path=path), "supertonic")
                self.assertTrue(valid_wav(path))
                self.assertEqual(speak(text, settings(), threading.Event(),
                                       cache_path=path), "supertonic")
            self.assertEqual(len(created), 1)
            self.assertEqual(len(played), 2)
            self.assertEqual(played, [str(path), str(path)])

    def test_noncached_piper_path_still_uses_global_path(self):
        from satou.voice.tts import speak
        cfg = settings(tts_backend="piper", piper_model="unused",
                       tts_chunked=False)
        def synth(text, target, cancel, speed=1.0):
            make_wav(target)
            return 0.0
        with patch("satou.voice.piper_backend.PIPER_ENGINE.load",
                   return_value=0.0), \
             patch("satou.voice.piper_backend.PIPER_ENGINE.synthesize",
                   side_effect=synth), \
             patch("satou.voice.tts._play_file",
                   return_value=0.0) as play:
            self.assertEqual(speak("Halo.", cfg, threading.Event()), "piper")
            play.assert_called_once()

    def test_corrupted_cache_is_regenerated(self):
        from satou.voice.tts import speak
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.wav"
            path.write_bytes(b"invalid corrupted WAV")
            def fake_synth(text, cfg, cancel, *, on_speaking=None,
                           player=None, progressive_override=None):
                source = Path(directory) / "new.wav"
                make_wav(source)
                player(source, cancel, on_speaking)
            with patch("satou.voice.supertonic_backend.speak_supertonic",
                       side_effect=fake_synth) as synth, \
                 patch("satou.voice.tts._play_file", return_value=0.0):
                speak("Aku sepertinya salah dengar...", settings(),
                      threading.Event(), cache_path=path)
            synth.assert_called_once()
            self.assertTrue(valid_wav(path))

    def test_cancelled_audio_never_writes_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, dest = root / "source.wav", root / "cached.wav"
            make_wav(source)
            cancel = threading.Event()
            cancel.set()
            self.assertFalse(store_if_valid(source, dest, cancel))
            self.assertFalse(dest.exists())
            cancel.clear()
            self.assertTrue(store_if_valid(source, dest, cancel))
            self.assertTrue(valid_wav(dest))


if __name__ == "__main__":
    unittest.main()
