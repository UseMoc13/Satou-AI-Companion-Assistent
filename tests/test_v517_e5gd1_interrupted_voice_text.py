"""E5g-d1: offline ESC text preview without replay, extra inference or saves."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.interrupted_reply import (
    interrupted_reply_line, MAX_INTERRUPTED_DISPLAY_CHARS,
)
from satou.voice.live_stream import speak_token_stream


class PreviewFormatTests(unittest.TestCase):
    def test_generation_complete_is_distinguished_from_audio_completion(self):
        line = interrupted_reply_line(
            "Semua kalimat model sudah dibuat.",
            generation_complete=True,
        )
        self.assertIn("teks lengkap; audio dihentikan", line)
        self.assertIn("Semua kalimat model sudah dibuat.", line)
        self.assertNotIn("teks parsial", line)

    def test_partial_answer_is_clearly_marked_not_fake_completion(self):
        line = interrupted_reply_line(
            "Java adalah bahasa", generation_complete=False,
        )
        self.assertIn("teks parsial; respons dibatalkan", line)
        self.assertNotIn("teks lengkap", line)

    def test_missing_or_nontext_output_is_not_fabricated(self):
        for val in ("", None, True, 42, "\x1b\r\n"):
            with self.subTest(val=val):
                self.assertIsNone(interrupted_reply_line(
                    val, generation_complete=False))

    def test_terminal_controls_and_unicode_bidi_are_not_interpreted(self):
        content = "Halo\x1b[31m\x00\u202eJava\u202c\nPython"
        preview = interrupted_reply_line(content, generation_complete=False)
        self.assertNotIn("\x1b", preview)
        self.assertNotIn("\u202e", preview)
        self.assertNotIn("\u202c", preview)
        self.assertNotIn("\x00", preview)
        self.assertIn("Java", preview)
        self.assertIn("\nPython", preview)

    def test_bounded_preview_never_shows_far_end_marker(self):
        content = "x" * 9000 + "SECRET_END_SENTINEL"
        preview = interrupted_reply_line(content, generation_complete=True)
        self.assertIn("tampilan dipotong", preview)
        self.assertNotIn("SECRET_END_SENTINEL", preview)
        self.assertLess(len(preview), MAX_INTERRUPTED_DISPLAY_CHARS + 160)

    def test_safe_assistant_name_fallback(self):
        line = interrupted_reply_line(
            "Halo", generation_complete=True,
            assistant_name="\x1b\u202eSatou\x00",
        )
        self.assertIn("Satou [", line)
        self.assertNotIn("\x1b", line)
        self.assertNotIn("\u202e", line)


class VoiceStreamCompletionTests(unittest.TestCase):
    @staticmethod
    def fake_voice():
        class FakeVoice:
            def synthesize(self, text, path, cancel, speed=1.0):
                with wave.open(str(path), "wb") as writer:
                    writer.setnchannels(1)
                    writer.setsampwidth(2)
                    writer.setframerate(22050)
                    writer.writeframes(b"\x00\x00" * 100)
                return 0.01
        return FakeVoice()

    @staticmethod
    def config():
        return SimpleNamespace(
            tts_chunk_chars=145, piper_speed=0.85, profile=False
        )

    def test_esc_during_playback_after_llm_done_keeps_entire_answer(self):
        cancel = threading.Event()
        def stop_on_playback(path, stop, callback):
            if callback:
                callback()
            stop.set()
            return 0.01
        result = speak_token_stream(
            iter(["Satu kalimat model telah selesai."]),
            self.config(), cancel, engine=self.fake_voice(),
            player=stop_on_playback,
        )
        self.assertFalse(result["complete"])
        self.assertTrue(result["generation_complete"])
        self.assertEqual(result["answer"], "Satu kalimat model telah selesai.")
        self.assertEqual(result["chunks"], 1)

    def test_esc_before_next_token_returns_only_partial_text(self):
        cancel = threading.Event()
        release_second = threading.Event()

        def tokens():
            yield "Kalimat pertama sudah dihasilkan. "
            release_second.wait(timeout=2)
            yield "Kalimat kedua yang seharusnya tidak ditampilkan."

        def cancel_first(path, stop, callback):
            if callback:
                callback()
            stop.set()
            release_second.set()
            return 0.01

        result = speak_token_stream(
            tokens(), self.config(), cancel,
            engine=self.fake_voice(), player=cancel_first,
        )
        self.assertFalse(result["complete"])
        self.assertFalse(result["generation_complete"])
        self.assertEqual(result["answer"], "Kalimat pertama sudah dihasilkan. ")


def make_engine(*, preview):
    settings = SimpleNamespace(
        name="Satou",
        profile=False,
        stt_phrase_correction=False,
        tts_backend="piper",
        piper_model="model.onnx",
        llm_streaming=True,
        tts_chunked=True,
        voice_show_interrupted_text=preview,
    )
    assistant = Mock()
    assistant.settings = settings
    assistant.reply_stream.return_value = iter(["Contoh jawaban"])
    return VoiceEngine(assistant), assistant


class EngineInterruptedTextTests(unittest.TestCase):
    @staticmethod
    def run_voice(engine, result, *, cancelled):
        def fake_voice(*args, **kwargs):
            if cancelled:
                args[2].set()
            return result
        with patch("satou.voice.tts.tts_backend", return_value="piper"), \
             patch("satou.voice.piper_backend.PIPER_ENGINE.load"), \
             patch("satou.voice.live_stream.speak_token_stream",
                   side_effect=fake_voice), \
             redirect_stdout(io.StringIO()) as out:
            engine._process_turn(None, engine._cancel, confirmed_text="Jelaskan JavaScript")
        return out.getvalue()

    def test_escape_shows_completed_generation_even_when_tts_incomplete(self):
        engine, assistant = make_engine(preview=True)
        result = {
            "answer": "JavaScript berjalan pada berbagai runtime.",
            "complete": False, "generation_complete": True,
        }
        printed = self.run_voice(engine, result, cancelled=True)
        self.assertIn("teks lengkap; audio dihentikan", printed)
        self.assertIn(result["answer"], printed)
        self.assertNotIn("Satou [stream]", printed)
        assistant.reply_stream.assert_called_once()

    def test_partial_response_is_labeled_as_partial(self):
        engine, _ = make_engine(preview=True)
        result = {
            "answer": "JavaScript adalah",
            "complete": False, "generation_complete": False,
        }
        printed = self.run_voice(engine, result, cancelled=True)
        self.assertIn("teks parsial; respons dibatalkan", printed)
        self.assertIn("JavaScript adalah", printed)

    def test_disabled_feature_keeps_legacy_silent_cancel(self):
        engine, _ = make_engine(preview=False)
        printed = self.run_voice(engine, {
            "answer": "Isi jawaban", "complete": False,
            "generation_complete": True,
        }, cancelled=True)
        self.assertNotIn("Isi jawaban", printed)
        self.assertNotIn("teks lengkap", printed)

    def test_no_cancel_never_prints_incomplete_text(self):
        engine, _ = make_engine(preview=True)
        printed = self.run_voice(engine, {
            "answer": "Jawaban hilang",
            "complete": False, "generation_complete": False,
        }, cancelled=False)
        self.assertNotIn("Jawaban hilang", printed)

    def test_normal_full_completion_preserves_existing_output_once(self):
        engine, _ = make_engine(preview=True)
        printed = self.run_voice(engine, {
            "answer": "Semua selesai.", "complete": True,
            "generation_complete": True,
        }, cancelled=False)
        self.assertEqual(printed.count("Semua selesai."), 1)
        self.assertIn("Satou [stream] >", printed)
        self.assertNotIn("audio dihentikan", printed)

    def test_escape_with_no_model_text_does_not_print_empty_preview(self):
        engine, _ = make_engine(preview=True)
        printed = self.run_voice(engine, {
            "answer": "", "complete": False,
            "generation_complete": False,
        }, cancelled=True)
        self.assertNotIn("teks parsial", printed)
        self.assertNotIn("teks lengkap", printed)

    def test_cancel_during_confirmation_never_invokes_reply(self):
        engine, assistant = make_engine(preview=True)
        engine.phase = VoicePhase.PROCESSING
        with redirect_stdout(io.StringIO()) as out:
            engine._handle("confirm_required", "Halo apa kabar?")
            engine._handle("esc")
        self.assertIn("Transkripsi dibatalkan", out.getvalue())
        self.assertNotIn("teks lengkap", out.getvalue())
        assistant.reply_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
