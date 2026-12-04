"""C5.1 deterministic Supertonic playback-start and ESC stop QA.

All audio devices and mixer calls are synthetic. No model, mic, camera,
network, Groq, personal files or desktop input is opened.
"""
from __future__ import annotations

from pathlib import Path
import sys
import threading
import types
import unittest
import wave
from unittest.mock import patch

from satou.voice.supertonic_audio import persistent_wav_player
from satou.voice.supertonic_live import speak_supertonic_stream
from satou.voice.tts import _play_file


class FakeMusic:
    def __init__(self):
        self.events = []
        self.busy_calls = 0
        self.fail_play = False
        self.after_load = None

    def load(self, filename):
        self.events.append("load")
        if self.after_load is not None:
            self.after_load()

    def play(self):
        self.events.append("play")
        if self.fail_play:
            raise RuntimeError("synthetic device failure")

    def get_busy(self):
        self.busy_calls += 1
        return self.busy_calls < 3

    def stop(self):
        self.events.append("stop")

    def unload(self):
        self.events.append("unload")


class FakeMixer:
    def __init__(self):
        self.music = FakeMusic()
        self.events = []

    def init(self):
        self.events.append("init")

    def quit(self):
        self.events.append("quit")


def settings():
    return types.SimpleNamespace(
        tts_chunk_chars=65, supertonic_language="auto", language="id",
        supertonic_volume_gain=1.0, profile=False, character_id="capri")


def synth(text, language, wav, cfg, cancel):
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(b"\x00\x00" * 100)
    return True


class SupertonicPlaybackStartTests(unittest.TestCase):
    def stub(self):
        mixer = FakeMixer()
        pygame = types.SimpleNamespace(mixer=mixer, error=RuntimeError)
        return mixer, patch.dict(sys.modules, {"pygame": pygame})

    def test_callback_only_after_playback_has_started(self):
        mixer, context = self.stub()
        stop = threading.Event()
        callbacks = []
        with context, patch("satou.voice.supertonic_audio.time.sleep") as sleeping:
            with persistent_wav_player() as play:
                play(Path("synthetic.wav"), stop, lambda: callbacks.append(
                    tuple(mixer.music.events)))
        self.assertEqual(len(callbacks), 1)
        self.assertEqual(callbacks[0], ("load", "play"))
        self.assertEqual(mixer.events, ["init", "quit"])
        self.assertIn("unload", mixer.music.events)
        sleeping.assert_called_with(0.01)

    def test_playback_failure_never_fakes_speaking_and_unloads(self):
        mixer, context = self.stub()
        mixer.music.fail_play = True
        callbacks = []
        with context, persistent_wav_player() as play:
            with self.assertRaisesRegex(RuntimeError, "synthetic device failure"):
                play(Path("synthetic.wav"), threading.Event(),
                     lambda: callbacks.append(True))
        self.assertEqual(callbacks, [])
        self.assertEqual(mixer.music.events[:2], ["load", "play"])
        self.assertIn("unload", mixer.music.events)
        self.assertEqual(mixer.events, ["init", "quit"])

    def test_cancel_before_loading_never_starts_audio(self):
        mixer, context = self.stub()
        stop = threading.Event()
        stop.set()
        with context, persistent_wav_player() as play:
            self.assertEqual(play(Path("synthetic.wav"), stop), 0.0)
        self.assertNotIn("load", mixer.music.events)
        self.assertNotIn("play", mixer.music.events)

    def test_cancel_after_loading_never_starts_audio(self):
        mixer, context = self.stub()
        stop = threading.Event()
        mixer.music.after_load = stop.set
        with context, persistent_wav_player() as play:
            self.assertEqual(play(Path("synthetic.wav"), stop), 0.0)
        self.assertIn("load", mixer.music.events)
        self.assertNotIn("play", mixer.music.events)
        self.assertIn("unload", mixer.music.events)

    def test_cancel_during_playback_stops_without_sleeping_again(self):
        mixer, context = self.stub()
        stop = threading.Event()
        with context, patch("satou.voice.supertonic_audio.time.sleep") as wait:
            def cancel_on_sleep(seconds):
                stop.set()
            wait.side_effect = cancel_on_sleep
            with persistent_wav_player() as play:
                play(Path("synthetic.wav"), stop)
        self.assertEqual(wait.call_count, 1)
        wait.assert_called_once_with(0.01)
        self.assertIn("stop", mixer.music.events)
        self.assertIn("unload", mixer.music.events)

    def test_default_player_announces_only_after_successful_play(self):
        mixer, context = self.stub()
        callbacks = []
        with context, patch("satou.voice.tts.time.sleep") as waiting:
            _play_file(Path("synthetic.wav"), threading.Event(),
                       lambda: callbacks.append(tuple(mixer.music.events)))
        self.assertEqual(callbacks, [("load", "play")])
        waiting.assert_called_with(0.01)
        self.assertIn("unload", mixer.music.events)
        self.assertEqual(mixer.events, ["init", "quit"])

    def test_default_player_failure_never_claims_speaking(self):
        mixer, context = self.stub()
        mixer.music.fail_play = True
        callback = []
        with context:
            with self.assertRaisesRegex(RuntimeError, "synthetic device failure"):
                _play_file(Path("synthetic.wav"), threading.Event(),
                           lambda: callback.append(True))
        self.assertEqual(callback, [])
        self.assertIn("unload", mixer.music.events)
        self.assertEqual(mixer.events, ["init", "quit"])

    def test_default_player_cancel_after_load_never_plays(self):
        mixer, context = self.stub()
        cancel = threading.Event()
        mixer.music.after_load = cancel.set
        with context:
            self.assertEqual(_play_file(Path("synthetic.wav"), cancel), 0.0)
        self.assertEqual(mixer.music.events[0], "load")
        self.assertNotIn("play", mixer.music.events)
        self.assertIn("unload", mixer.music.events)

    def test_default_player_interrupt_poll_is_ten_ms(self):
        mixer, context = self.stub()
        cancel = threading.Event()
        with context, patch("satou.voice.tts.time.sleep") as sleeping:
            def cancel_after_first_poll(seconds):
                cancel.set()
            sleeping.side_effect = cancel_after_first_poll
            _play_file(Path("synthetic.wav"), cancel)
        sleeping.assert_called_once_with(0.01)
        self.assertIn("stop", mixer.music.events)

    def test_first_playback_timestamp_is_distinct_from_queued_audio(self):
        seen = []
        def play(path, cancel, cb):
            self.assertTrue(path.is_file())
            if cb:
                cb()
            return 0.0
        result = speak_supertonic_stream(
            iter(["Halo! Selamat datang di Capri."]),
            settings(), threading.Event(),
            synth=synth, player=play,
            on_speaking=lambda: seen.append("speaking"),
            on_chunk=lambda chunk: seen.append(chunk))
        self.assertTrue(result["complete"])
        # A single token containing two completed sentences becomes two
        # valid TTS chunks. The playback-start callback must still fire
        # only once, while each audio chunk emits its own text callback.
        self.assertEqual(result["chunks"], 2)
        self.assertIsNotNone(result["first_audio"])
        self.assertIsNotNone(result["first_playback"])
        self.assertGreaterEqual(result["first_playback"], result["first_audio"])
        self.assertEqual(seen.count("speaking"), 1)
        self.assertEqual(seen[0], "speaking")
        self.assertEqual(len(seen), result["chunks"] + 1)
        self.assertTrue(all(type(piece) is str and piece.strip()
                            for piece in seen[1:]))

    def test_duplicate_player_callback_never_duplicates_chunk_or_voice_start(self):
        events = []
        def bad_player(path, cancel, cb):
            cb()
            cb()
            return 0.0
        result = speak_supertonic_stream(
            iter(["Halo, ini jawaban singkat untuk diuji."]),
            settings(), threading.Event(), synth=synth, player=bad_player,
            on_chunk=lambda piece: events.append(("chunk", piece)),
            on_speaking=lambda: events.append(("start", None)))
        self.assertEqual(result["chunks"], 1)
        self.assertEqual([kind for kind, _ in events], ["start", "chunk"])

    def test_audio_stub_without_actual_start_callback_is_not_claimed(self):
        result = speak_supertonic_stream(
            iter(["Halo, saya Capri."]), settings(), threading.Event(),
            synth=synth, player=lambda *args: 0.0)
        self.assertTrue(result["complete"])
        self.assertIsNotNone(result["first_audio"])
        self.assertIsNone(result["first_playback"])

    def test_no_tokens_cannot_invent_first_playback(self):
        result = speak_supertonic_stream(iter([]), settings(),
                                        threading.Event(), synth=synth,
                                        player=lambda *args: 0.0)
        self.assertEqual(result["chunks"], 0)
        self.assertIsNone(result["first_playback"])


if __name__ == "__main__":
    unittest.main()
