"""Offline tests of managed GUI token overlap and speech-only identity hints."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.gui_stream import AudioCancel, run_gui_stream
from satou.voice.supertonic_pronunciation import pronunciation_text
from satou.voice.engine import VoiceEngine


class FirstAudioTests(unittest.TestCase):
    def run_turn(self, reply, stream, cancel=None):
        cancel = cancel or threading.Event()
        assistant = Mock()
        assistant.reply_stream.side_effect = reply
        publish, speak, chunk, warn = Mock(), Mock(), Mock(), Mock()
        run_gui_stream(assistant, "Halo", SimpleNamespace(profile=False), cancel,
                       publish, speak, chunk, warn, stream=stream)
        assistant.reply_stream.assert_called_once_with("Halo", cancel=cancel)
        return publish, speak, chunk, warn

    def test_audio_can_start_before_llm_finishes(self):
        started = threading.Event()
        def reply(*args, **kwargs):
            yield "Halo, saya Capri. "
            if not started.wait(3):
                raise TimeoutError("First audio was blocked by LLM")
            yield "Senang bertemu kamu."
        def stream(tokens, cfg, cancel, on_speaking, on_chunk):
            for token in tokens:
                on_chunk(token)
                if not started.is_set():
                    on_speaking()
                    started.set()
        publish, speak, chunk, warn = self.run_turn(reply, stream)
        publish.assert_called_once_with("Halo, saya Capri. Senang bertemu kamu.")
        speak.assert_called_once()
        self.assertEqual(chunk.call_count, 2)
        warn.assert_not_called()

    def test_audio_failure_does_not_cancel_text_generation(self):
        failed = threading.Event()
        cancel = threading.Event()
        def reply(*args, **kwargs):
            yield "Pembuka. "
            if not failed.wait(3):
                raise TimeoutError("Audio was not started")
            for _ in range(90):
                yield "lanjut "
        def stream(tokens, cfg, audio_cancel, **kw):
            next(tokens)
            audio_cancel.set()
            failed.set()
            raise RuntimeError("device")
        publish, _, _, warn = self.run_turn(reply, stream, cancel)
        self.assertFalse(cancel.is_set())
        publish.assert_called_once_with("Pembuka. " + "lanjut "*90)
        warn.assert_called_once_with("TTS chat teks gagal: RuntimeError")

    def test_user_cancel_stops_both_paths(self):
        cancel = threading.Event()
        started = threading.Event()
        def reply(*args, **kwargs):
            yield "Halo. "
            if not started.wait(3):
                raise TimeoutError("Audio did not start")
            yield "Tidak boleh dikirim"
        def stream(tokens, cfg, audio_cancel, **kw):
            next(tokens)
            cancel.set()
            self.assertTrue(audio_cancel.is_set())
            started.set()
            self.assertEqual(list(tokens), [])
        publish, _, _, warn = self.run_turn(reply, stream, cancel)
        publish.assert_called_once_with("Pertanyaan teks dibatalkan.", error=True)
        warn.assert_not_called()

    def test_empty_text_reports_once(self):
        def stream(tokens, cfg, cancel, **kw):
            self.assertEqual(list(tokens), [])
        publish, speak, _, warn = self.run_turn(lambda *a, **k: iter([]), stream)
        publish.assert_called_once_with("Respons model kosong.", error=True)
        speak.assert_not_called()
        warn.assert_not_called()

    def test_linked_cancel_is_one_directional(self):
        parent = threading.Event()
        child = AudioCancel(parent)
        child.set()
        self.assertTrue(child.is_set())
        self.assertFalse(parent.is_set())
        other = AudioCancel(parent)
        parent.set()
        self.assertTrue(other.is_set())

    def test_managed_engine_selects_overlap_for_satou(self):
        # H39 routes Capri typed turns through complete-answer processing
        # for prose/companion polish. Early token+audio overlap remains
        # available for Satou only. Keep this older S13 test scoped correctly.
        settings = SimpleNamespace(character_id="satou", tts_backend="supertonic",
                                   llm_streaming=True, supertonic_live_stream=True,
                                   profile=False)
        ai = Mock(settings=settings)
        engine = VoiceEngine(ai)
        feed = Mock()
        with patch.object(engine, "_await_confirmation_audio_idle", return_value=True), \
             patch("satou.voice.gui_stream.run_gui_stream") as run:
            engine._process_gui_chat("chat-1", "Halo", threading.Event(), feed)
        run.assert_called_once()
        ai.reply_stream.assert_not_called()
        self.assertEqual(engine.events.get_nowait()[0], "done")

    def test_capri_typed_turn_uses_completed_answer_not_early_overlap(self):
        settings = SimpleNamespace(character_id="capri", tts_backend="supertonic",
                                   llm_streaming=True, supertonic_live_stream=True,
                                   profile=False)
        ai = Mock(settings=settings)
        ai.reply_stream.return_value = iter(["Halo dari Capri."])
        engine = VoiceEngine(ai)
        feed = Mock()
        with patch.object(engine, "_await_confirmation_audio_idle", return_value=True), \
             patch.object(engine, "_speak_gui_answer") as speak, \
             patch("satou.voice.gui_stream.run_gui_stream") as overlap:
            engine._process_gui_chat("chat-1", "Halo", threading.Event(), feed)
        overlap.assert_not_called()
        ai.reply_stream.assert_called_once()
        feed.publish_result.assert_called_once_with("chat-1", "Halo dari Capri.")
        speak.assert_called_once()
        self.assertEqual(engine.events.get_nowait()[0], "done")

    def test_identity_hint_scoped_and_does_not_change_visible_answer(self):
        capri = SimpleNamespace(character_id="capri")
        satou = SimpleNamespace(character_id="satou")
        self.assertEqual(pronunciation_text("Namaku Capri.", "id", capri), "Nama saya Capri.")
        self.assertEqual(pronunciation_text("Namaku Satou.", "id", satou), "Namaku, Satou.")
        for text, lang, cfg in (
            ("Namaku Capri.", "en", capri),
            ("Namaku Capri.", "id", satou),
            ("Namaku Capri.", "id", SimpleNamespace()),
            ("Capri sedang belajar.", "id", capri),
        ):
            self.assertEqual(pronunciation_text(text, lang, cfg), text)


if __name__ == "__main__":
    unittest.main()
