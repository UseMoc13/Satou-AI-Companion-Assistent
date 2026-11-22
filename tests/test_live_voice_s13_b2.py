import io
import json
from pathlib import Path
import queue
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.kokoro_backend import KokoroWorker, split_phrases, speak_kokoro
from satou.voice.runtime_style import styled_player
from satou.voice.studio_profiles import defaults
from satou.voice.tts import tts_backend, speak


class LiveVoiceTests(unittest.TestCase):
    def test_explicit_kokoro_not_auto(self):
        self.assertEqual(tts_backend("kokoro", ""), "kokoro")
        self.assertEqual(tts_backend("auto", "", "nt"), "windows")

    def test_split_bounded_text(self):
        parts = list(split_phrases("hi there. " + "x" * 600, 145))
        self.assertTrue(all(0 < len(p) <= 145 for p in parts))
        self.assertEqual("".join(parts).replace(" ", ""), ("hi there. " + "x"*600).replace(" ", ""))

    def test_split_reject_overlong(self):
        with self.assertRaises(ValueError):
            list(split_phrases("x"*12001))

    def test_disabled_style_preserves_player(self):
        player = Mock()
        self.assertIs(styled_player(SimpleNamespace(), "supertonic", player), player)

    def test_dry_preset_preserves_player(self):
        player = Mock()
        with patch("satou.voice.runtime_style.preset_for", return_value=defaults()):
            self.assertIs(styled_player(None, "kokoro", player), player)

    def test_style_effect_failure_only_one_attempt(self):
        player = Mock(return_value=1.)
        with patch("satou.voice.runtime_style.preset_for", return_value=defaults("soft")), \
             patch("satou.voice.runtime_style.render_style", side_effect=ValueError("bad")) as render:
            play = styled_player(None, "kokoro", player)
            cancel = threading.Event()
            play(Path("dry.wav"), cancel)
            play(Path("second.wav"), cancel)
        self.assertEqual(render.call_count, 1)
        self.assertEqual(player.call_count, 2)

    def test_cancel_after_style_prevents_play(self):
        player = Mock()
        cancel = threading.Event()
        def render(*args, **kwargs):
            cancel.set()
            return Path("styled.wav")
        with patch("satou.voice.runtime_style.preset_for", return_value=defaults("soft")), \
             patch("satou.voice.runtime_style.render_style", side_effect=render):
            styled_player(None, "supertonic", player)(Path("dry.wav"), cancel)
        player.assert_not_called()

    def test_playback_exception_not_replayed(self):
        player = Mock(side_effect=RuntimeError("audio device"))
        with patch("satou.voice.runtime_style.preset_for", return_value=defaults("soft")), \
             patch("satou.voice.runtime_style.render_style", return_value=Path("styled.wav")):
            with self.assertRaises(RuntimeError):
                styled_player(None, "kokoro", player)(Path("dry.wav"), threading.Event())
        player.assert_called_once()

    def test_ipc_reader_accepts_only_objects(self):
        q = queue.Queue()
        KokoroWorker._read(SimpleNamespace(stdout=io.StringIO('{"ready":true}\n[]\n')), q)
        self.assertEqual(q.get_nowait(), {"ready": True})
        self.assertEqual(q.get_nowait(), {"exited": True})

    def test_cancelled_worker_does_not_spawn(self):
        worker = KokoroWorker()
        cancel = threading.Event()
        cancel.set()
        with patch("satou.voice.kokoro_backend.subprocess.Popen") as popen:
            self.assertFalse(worker._start(None, cancel))
        popen.assert_not_called()

    def test_worker_reuses_identity(self):
        worker = KokoroWorker()
        worker._proc = Mock()
        worker._proc.poll.return_value = None
        worker._identity = (Path("python"), Path("model"), 53, 1.1, 4)
        with patch("satou.voice.kokoro_backend.configuration",
                   return_value=(*worker._identity, 90)), \
             patch("satou.voice.kokoro_backend.subprocess.Popen") as popen:
            self.assertTrue(worker._start(None, threading.Event()))
        popen.assert_not_called()

    def test_worker_cancel_await_stops(self):
        worker = KokoroWorker()
        cancel = threading.Event()
        cancel.set()
        with patch.object(worker, "_stop") as stop:
            self.assertIsNone(worker._await(cancel, 90))
        stop.assert_called_once()

    def test_kokoro_chunk_playback_stops(self):
        cancel = threading.Event()
        player = Mock(side_effect=lambda *a: cancel.set())
        with patch("satou.voice.kokoro_backend.WORKER.synthesize", return_value=True) as synth:
            speak_kokoro("a "*300, SimpleNamespace(tts_chunk_chars=145), cancel, player=player)
        self.assertEqual(synth.call_count, 1)
        self.assertEqual(player.call_count, 1)

    def test_tts_dispatch(self):
        settings = SimpleNamespace(tts_backend="kokoro", piper_model="")
        with patch("satou.voice.kokoro_backend.speak_kokoro") as run:
            self.assertEqual(speak("Hello.", settings, threading.Event()), "kokoro")
        run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
