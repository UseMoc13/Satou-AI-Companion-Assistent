"""E5f-a: cold Piper priming and first-playback timing, 100% offline mocks.

No network, no actual GPU, whisper model, audio output, model downloads,
user transcripts, or persistent files. Temporary fake WAVs are deleted.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import sys
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.tts import prime_piper, _play_file
from satou.voice.engine import VoiceEngine
from satou.voice.live_stream import speak_token_stream


def valid_wav(path):
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(b"\x00\x00" * 100)


class FakePiper:
    def __init__(self, *, empty=False):
        self.calls = []
        self.empty = empty
        self.outpath = None

    def synthesize(self, text, path, cancel, speed=1.0):
        self.calls.append((text, speed, cancel.is_set()))
        self.outpath = Path(path)
        if self.empty:
            self.outpath.touch()
        else:
            valid_wav(self.outpath)
        return 0.17


def fake_settings(**kwargs):
    values = {
        "piper_prime_enabled": False, "tts_backend": "piper",
        "piper_model": "dummy.onnx", "piper_speed": 1.0,
        "tts_chunk_chars": 70, "profile": False, "warmup_voice": True,
        "chat_model": "qwen3.5:2b", "num_ctx": 4096, "keep_alive": "30m",
        "stt_model": "base", "stt_device": "cpu", "stt_compute": "int8",
    }
    return SimpleNamespace(**{**values, **kwargs})


class SilentPrimingTests(unittest.TestCase):
    def test_default_off_never_synthesizes(self):
        p = FakePiper()
        self.assertIsNone(prime_piper(fake_settings(), engine=p))
        self.assertEqual(p.calls, [])

    def test_optin_generates_one_fixed_silent_wav_and_deletes_it(self):
        p = FakePiper()
        elapsed = prime_piper(fake_settings(piper_prime_enabled=True), engine=p)
        self.assertEqual(elapsed, 0.17)
        self.assertEqual(p.calls, [("Halo.", 1.0, False)])
        self.assertFalse(p.outpath.exists())

    def test_other_backend_never_uses_piper(self):
        p = FakePiper()
        value = prime_piper(fake_settings(
            piper_prime_enabled=True, tts_backend="windows"
        ), engine=p)
        self.assertIsNone(value)
        self.assertEqual(p.calls, [])

    def test_priming_rejects_invalid_speed_before_synth(self):
        p = FakePiper()
        with self.assertRaisesRegex(ValueError, "SATOU_PIPER_SPEED"):
            prime_piper(fake_settings(
                piper_prime_enabled=True, piper_speed=0.4
            ), engine=p)
        self.assertEqual(p.calls, [])

    def test_priming_empty_wav_fails_closed_and_cleans_up(self):
        p = FakePiper(empty=True)
        with self.assertRaisesRegex(RuntimeError, "WAV kosong"):
            prime_piper(fake_settings(piper_prime_enabled=True), engine=p)
        self.assertFalse(p.outpath.exists())

    def test_voice_startup_off_never_primes(self):
        assistant = Mock()
        assistant.settings = fake_settings(piper_prime_enabled=False)
        assistant.local.preload.return_value = {"load_duration": 0}
        assistant._thermal_guard = None
        voice = VoiceEngine(assistant)
        with patch.dict("sys.modules", {
            "faster_whisper": SimpleNamespace(WhisperModel=Mock())
        }), patch("satou.voice.tts.warmup_piper", return_value=0.1), patch(
            "satou.voice.tts.prime_piper"
        ) as prime, redirect_stdout(io.StringIO()):
            voice.warmup()
        prime.assert_not_called()

    def test_voice_startup_optin_primes_once_and_does_not_play(self):
        assistant = Mock()
        assistant.settings = fake_settings(piper_prime_enabled=True, profile=True)
        assistant.local.preload.return_value = {"load_duration": 0}
        assistant._thermal_guard = None
        voice = VoiceEngine(assistant)
        with patch.dict("sys.modules", {
            "faster_whisper": SimpleNamespace(WhisperModel=Mock())
        }), patch("satou.voice.tts.warmup_piper", return_value=0.1), patch(
            "satou.voice.tts.prime_piper", return_value=0.17
        ) as prime, patch("satou.voice.tts._play_file") as player, redirect_stdout(io.StringIO()) as output:
            voice.warmup()
        prime.assert_called_once_with(assistant.settings)
        player.assert_not_called()
        self.assertIn("no playback", output.getvalue())

    def test_priming_exception_is_optional_and_does_not_break_startup(self):
        assistant = Mock()
        assistant.settings = fake_settings(piper_prime_enabled=True)
        assistant.local.preload.return_value = {"load_duration": 0}
        assistant._thermal_guard = None
        voice = VoiceEngine(assistant)
        with patch.dict("sys.modules", {
            "faster_whisper": SimpleNamespace(WhisperModel=Mock())
        }), patch("satou.voice.tts.warmup_piper", return_value=0.1), patch(
            "satou.voice.tts.prime_piper", side_effect=RuntimeError("secret private file")
        ), redirect_stdout(io.StringIO()) as output:
            voice.warmup()
        self.assertIn("priming dilewati", output.getvalue())
        self.assertNotIn("secret private file", output.getvalue())


class PlaybackTimestampTests(unittest.TestCase):
    def test_player_callback_is_after_music_play_request(self):
        sequence = []
        class FakeMusic:
            def load(self, path):
                sequence.append("load")
            def play(self):
                sequence.append("play")
            def get_busy(self):
                return False
            def stop(self):
                sequence.append("stop")
            def unload(self):
                pass
        fake_pygame = SimpleNamespace(
            mixer=SimpleNamespace(
                init=lambda: sequence.append("mixer_init"),
                music=FakeMusic(),
                quit=lambda: sequence.append("mixer_quit"),
            ),
            error=RuntimeError,
        )
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.wav"
            valid_wav(path)
            with patch.dict(sys.modules, {"pygame": fake_pygame}):
                _play_file(path, threading.Event(),
                           lambda: sequence.append("callback"))
        self.assertLess(sequence.index("play"), sequence.index("callback"))
        self.assertLess(sequence.index("callback"), sequence.index("stop"))

    def test_stream_reports_dispatch_and_callback_as_different_times(self):
        # on_speaking is intentionally sent to the FIRST audio chunk
        # only. Later WAVs must not announce a second playback start.
        # The previous test incorrectly required a callback on every
        # chunk and failed on a healthy two-chunk stream.
        played = []
        callback_calls = []
        def player(path, cancel, on_speaking):
            self.assertTrue(path.is_file())
            played.append(path.name)
            if len(played) == 1:
                self.assertIsNotNone(on_speaking)
                on_speaking()
                callback_calls.append("first")
            else:
                self.assertIsNone(on_speaking)
            return 0.01
        result = speak_token_stream(
            iter(["Halo. ", "Apa kabar?"]), fake_settings(),
            threading.Event(), engine=FakePiper(), player=player
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["chunks"], 2)
        self.assertEqual(len(played), 2)
        self.assertEqual(callback_calls, ["first"])
        self.assertIsNotNone(result["first_audio"])
        self.assertIsNotNone(result["first_playback_start"])
        self.assertGreaterEqual(result["first_playback_start"],
                                result["first_audio"])

    def test_stream_without_player_callback_never_fakes_playback_start(self):
        result = speak_token_stream(
            iter(["Halo."]), fake_settings(), threading.Event(),
            engine=FakePiper(), player=lambda *args: 0.01
        )
        self.assertTrue(result["complete"])
        self.assertIsNotNone(result["first_audio"])
        self.assertIsNone(result["first_playback_start"])

    def test_cancelled_stream_never_sets_audio_start(self):
        cancel = threading.Event()
        cancel.set()
        result = speak_token_stream(
            iter(["Halo."]), fake_settings(), cancel,
            engine=FakePiper(), player=lambda *args: 0.01,
        )
        self.assertFalse(result["complete"])
        self.assertIsNone(result["first_audio"])
        self.assertIsNone(result["first_playback_start"])


if __name__ == "__main__":
    unittest.main()
