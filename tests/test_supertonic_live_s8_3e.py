"""Offline S8.3-E tests for Ollama-token -> Supertonic queued audio."""
import threading
import time
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.supertonic_live import speak_supertonic_stream
from satou.voice.engine import VoiceEngine


def settings():
    return SimpleNamespace(
        tts_chunk_chars=65, supertonic_language="auto", language="id",
        supertonic_volume_gain=1.0, profile=False,
    )


def synth(text, lang, path, cfg, cancel):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"\x00\x00" * 100)
    return True


class SupertonicStreamTests(unittest.TestCase):
    def test_bilingual_output_order_and_full_answer(self):
        spoken = []
        callbacks = []
        def generate(text, lang, path, cfg, cancel):
            spoken.append((lang, text))
            return synth(text, lang, path, cfg, cancel)
        def play(path, cancel, cb):
            if cb:
                cb()
                callbacks.append("first")
            return 0.01
        result = speak_supertonic_stream(
            iter(["Hari ini kita lanjut coding Python, ",
                  "then we can play Hollow Knight. ",
                  "Aku senang membantu hari ini."]),
            settings(), threading.Event(), on_speaking=lambda: None,
            synth=generate, player=play,
        )
        self.assertTrue(result["complete"])
        self.assertIn("Hollow Knight", result["answer"])
        self.assertEqual([lang for lang, _ in spoken], ["id", "en", "id"])
        self.assertEqual(result["chunks"], 3)
        self.assertEqual(callbacks, ["first"])
        self.assertIsNotNone(result["first_audio"])

    def test_first_audio_before_later_token(self):
        ready = threading.Event()
        def generator():
            yield "Halo semuanya, apa kabar hari ini? "
            if not ready.wait(2):
                raise TimeoutError("Audio did not play before next token")
            yield "Aku ingin membantu kamu."
        def play(path, cancel, cb):
            ready.set()
            return 0.01
        result = speak_supertonic_stream(generator(), settings(), threading.Event(),
                                        synth=synth, player=play)
        self.assertTrue(result["complete"])
        self.assertTrue(ready.is_set())
        self.assertGreaterEqual(result["chunks"], 2)

    def test_esc_stops_new_audio(self):
        cancel = threading.Event()
        played = []
        def play(path, event, callback):
            played.append(path)
            cancel.set()
            return 0
        result = speak_supertonic_stream(
            iter(["Halo semuanya, apa kabar hari ini? ",
                  "Aku ingin membantu kamu.", "Terima kasih."]),
            settings(), cancel, synth=synth, player=play,
        )
        self.assertFalse(result["complete"])
        self.assertEqual(len(played), 1)

    def test_synthesis_failure_is_reported(self):
        def broken(*args):
            raise RuntimeError("synthetic failure")
        with self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            speak_supertonic_stream(iter(["Halo semuanya."]), settings(),
                                   threading.Event(), synth=broken, player=lambda *x: 0)

    def test_no_tokens_no_audio(self):
        result = speak_supertonic_stream(iter([]), settings(), threading.Event(),
                                        synth=synth, player=lambda *x: 0)
        self.assertTrue(result["complete"])
        self.assertEqual(result["chunks"], 0)

    def test_voice_engine_uses_supertonic_only_when_enabled(self):
        cfg = SimpleNamespace(
            name="Satou", profile=False, tts_backend="supertonic",
            llm_streaming=True, supertonic_live_stream=True,
            stt_phrase_correction=False, voice_concise=False,
        )
        a = SimpleNamespace(settings=cfg)
        a.reply_stream = lambda transcript, cancel=None: iter(["Halo semua."])
        a.reply = lambda transcript: ("Fallback", "chat")
        v = VoiceEngine(a)
        with patch.object(v, "_transcribe", return_value="Halo"), \
             patch("satou.voice.supertonic_live.speak_supertonic_stream",
                   return_value={"complete": True, "answer": "Halo semua.", "chunks": 1}) as streaming, \
             patch.object(v, "_speak") as fallback:
            v._process_turn(b"mic", threading.Event())
        streaming.assert_called_once()
        fallback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
