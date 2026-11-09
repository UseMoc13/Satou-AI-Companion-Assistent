"""E5g-d0: offline tests of local typed STT transcript review.

No audio device, keyboard hook, Whisper, LLM, network, voice synthesis,
SQLite write, filesystem persistence or personal transcript log.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.confirmation import confirmation_prompt, spoken_confirmation_prompt
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.typed_correction import (
    MAX_CORRECTION_CHARS, TypedCorrectionBuffer, validate_typed_correction,
)


def build_engine(*, typed=True, review_all=False, phrase_correction=True):
    settings = SimpleNamespace(
        voice_confirmation=True,
        voice_spoken_confirmation=False,
        voice_typed_correction_enabled=typed,
        voice_review_all=review_all,
        voice_confirm_logprob=-0.85,
        stt_phrase_correction=phrase_correction,
        tts_backend="windows",
        piper_model="",
        llm_streaming=False,
        profile=False,
        name="Satou",
    )
    assistant = SimpleNamespace(
        settings=settings,
        reply=Mock(return_value=("Jawaban berhasil.", "chat")),
    )
    engine = VoiceEngine(assistant)
    engine.phase = VoicePhase.PROCESSING
    return engine, assistant


class TypedInputBufferTests(unittest.TestCase):
    def test_exact_unicode_text_preserved_with_trim_only(self):
        self.assertEqual(
            validate_typed_correction("  Apa itu JavaScript?  "),
            "Apa itu JavaScript?",
        )
        self.assertEqual(validate_typed_correction("Hollow Knight"), "Hollow Knight")

    def test_empty_nonstring_oversize_newlines_bidi_controls_refused(self):
        cases = [None, True, 4, "", "  ", "x" * 501,
                 "first\nsecond", "foo\rbar", "x\x00y",
                 "\u202eJava", "foo\u2028bar", "foo\u200bbar"]
        for value in cases:
            with self.subTest(value=repr(value)[:30]):
                self.assertIsNone(validate_typed_correction(value))

    def test_max_chars_accepted(self):
        self.assertEqual(validate_typed_correction("X" * MAX_CORRECTION_CHARS),
                         "X" * MAX_CORRECTION_CHARS)

    def test_editor_backspace_then_submit(self):
        b = TypedCorrectionBuffer()
        for c in "Java Scrappe":
            self.assertEqual(b.feed(c)[0], "echo")
        self.assertEqual(b.feed("\x08"), ("backspace", None))
        self.assertEqual(b.feed("\x08"), ("backspace", None))
        for c in "pt":
            b.feed(c)
        self.assertEqual(b.feed("\r"), ("submit", "Java Scrappt"))
        self.assertEqual(b.text, "Java Scrappt")
        b.clear()
        self.assertEqual(b.text, "")

    def test_editor_cancel_does_not_submit(self):
        b = TypedCorrectionBuffer()
        for c in "JavaScript":
            b.feed(c)
        self.assertEqual(b.feed("\x1b"), ("cancel", None))
        self.assertEqual(b.feed("\x03"), ("cancel", None))

    def test_editor_ignores_control_and_overflow(self):
        b = TypedCorrectionBuffer()
        self.assertEqual(b.feed("\t"), ("ignore", None))
        self.assertEqual(b.feed("\u202e"), ("ignore", None))
        self.assertEqual(b.feed("long string"), ("ignore", None))
        for _ in range(500):
            b.feed("x")
        self.assertEqual(b.feed("y"), ("limit", None))
        self.assertEqual(len(b.text), 500)
        self.assertEqual(b.feed("\n"), ("submit", "x" * 500))

    def test_editor_invalid_whitespace_only_requires_retry(self):
        b = TypedCorrectionBuffer()
        for c in "  ":
            b.feed(c)
        self.assertEqual(b.feed("\r"), ("invalid", None))
        b.clear()
        b.feed("X")
        self.assertEqual(b.feed("\r"), ("submit", "X"))


class TypedReviewEngineTests(unittest.TestCase):
    def test_prompts_preserve_legacy_and_add_f7_opt_in(self):
        original = confirmation_prompt("Hollow kenaid")
        spoken = spoken_confirmation_prompt("Hollow kenaid")
        self.assertNotIn("F7", original)
        self.assertNotIn("F tujuh", spoken)
        self.assertIn("F7", confirmation_prompt(
            "Hollow kenaid", typed_enabled=True))
        self.assertIn("F tujuh", spoken_confirmation_prompt(
            "Hollow kenaid", typed_enabled=True))

    def test_no_default_F7_operation(self):
        engine, assistant = build_engine(typed=False)
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertIsNone(engine._typed_buffer.text or None)
        assistant.reply.assert_not_called()

    def test_F7_entry_never_calls_model_until_submit(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()) as output:
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
        self.assertIn("Ketik kalimat yang benar", output.getvalue())
        self.assertEqual(engine.phase, VoicePhase.TYPING_CORRECTION)
        assistant.reply.assert_not_called()

    def test_typed_correction_sent_once_without_stt_rerun_or_vocab_save(self):
        engine, assistant = build_engine()
        with patch.object(engine, "_transcribe") as stt, \
             patch.object(engine, "_speak"):
            with redirect_stdout(io.StringIO()) as output:
                engine._handle("confirm_required", "Jafa Script")
                engine._handle("f7")
                engine._handle("typed_correction",
                               "Apa perbedaan Java dan JavaScript?")
                engine._worker.join(timeout=3)
        self.assertIn("tidak otomatis disimpan ke kamus", output.getvalue())
        self.assertEqual(engine.phase, VoicePhase.PROCESSING)
        stt.assert_not_called()
        assistant.reply.assert_called_once_with(
            "Apa perbedaan Java dan JavaScript?")
        self.assertIsNone(engine._pending_transcript)
        self.assertEqual(engine._typed_buffer.text, "")

    def test_manual_text_skips_automatic_phrase_normalization(self):
        engine, assistant = build_engine(phrase_correction=True)
        with patch.object(engine, "_speak"):
            with redirect_stdout(io.StringIO()):
                engine._handle("confirm_required", "para kanalkan dirimu")
                engine._handle("f7")
                engine._handle("typed_correction", "para kanalkan dirimu")
                engine._worker.join(timeout=3)
        assistant.reply.assert_called_once_with("para kanalkan dirimu")

    def test_empty_multiline_and_bidi_are_never_forwarded(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            for invalid in (" ", "Jafa\nScript", "Java\u202eScript", "x" * 501):
                engine._handle("typed_correction", invalid)
        self.assertEqual(engine.phase, VoicePhase.TYPING_CORRECTION)
        assistant.reply.assert_not_called()

    def test_ESC_from_editing_drops_pending_and_no_LLM(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            engine._typed_buffer.feed("J")
            engine._handle("esc")
        self.assertIsNone(engine._pending_transcript)
        self.assertEqual(engine._typed_buffer.text, "")
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        assistant.reply.assert_not_called()

    def test_F9_from_editing_discards_text_and_re_records(self):
        engine, assistant = build_engine()
        with patch.object(engine, "_start_recording",
                          side_effect=lambda: setattr(
                              engine, "phase", VoicePhase.RECORDING)
                          ), redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            engine._typed_buffer.feed("J")
            engine._handle("f9")
        self.assertEqual(engine.phase, VoicePhase.RECORDING)
        self.assertIsNone(engine._pending_transcript)
        self.assertEqual(engine._typed_buffer.text, "")
        assistant.reply.assert_not_called()

    def test_F8_cannot_accidentally_accept_old_text_during_edit(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            engine._handle("f8")
        self.assertEqual(engine.phase, VoicePhase.TYPING_CORRECTION)
        assistant.reply.assert_not_called()

    def test_stale_done_during_edit_does_not_reset_to_idle(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            engine._handle("done", engine._cancel)
        self.assertEqual(engine.phase, VoicePhase.TYPING_CORRECTION)
        self.assertEqual(engine._pending_transcript, "Jafa Script")
        assistant.reply.assert_not_called()

    def test_quit_destroys_pending_typed_text(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
            engine._typed_buffer.feed("J")
            self.assertFalse(engine._handle("quit"))
        self.assertEqual(engine._typed_buffer.text, "")
        self.assertIsNone(engine._pending_transcript)
        assistant.reply.assert_not_called()

    def test_review_all_catches_high_score_entity_errors_without_model(self):
        engine, assistant = build_engine(review_all=True)
        engine._transcribe = Mock(return_value="Java Scrape atau Java?")
        engine._last_stt_score = -0.30
        with redirect_stdout(io.StringIO()):
            engine._process_turn(b"mock", engine._cancel)
        actions = []
        while not engine.events.empty():
            actions.append(engine.events.get_nowait())
        self.assertEqual([name for name, _ in actions], ["confirm_required", "done"])
        with redirect_stdout(io.StringIO()):
            for action in actions:
                engine._handle(*action)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        assistant.reply.assert_not_called()

    def test_review_all_flag_cannot_bypass_main_confirmation_off(self):
        engine, assistant = build_engine(review_all=True)
        engine.settings.voice_confirmation = False
        engine._transcribe = Mock(return_value="Java Scrape?")
        engine._last_stt_score = -0.3
        with patch.object(engine, "_speak"), redirect_stdout(io.StringIO()):
            engine._process_turn(b"mock", engine._cancel)
        assistant.reply.assert_called_once_with("Java Scrape?")

    def test_fake_windows_console_poll_submits_one_line_without_background_input(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
        chars = list("JavaScript\r")
        fake_msvcrt = SimpleNamespace(
            kbhit=lambda: bool(chars),
            getwch=lambda: chars.pop(0),
        )
        with patch.dict(sys.modules, {"msvcrt": fake_msvcrt}), \
             patch.object(engine, "_speak"), redirect_stdout(io.StringIO()):
            engine._poll_typed_correction()
            engine._worker.join(timeout=3)
        self.assertEqual(engine.phase, VoicePhase.PROCESSING)
        assistant.reply.assert_called_once_with("JavaScript")

    def test_windows_extended_function_key_is_ignored_not_text(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
        chars = ["\x00", "A", "O", "K", "\r"]
        fake_msvcrt = SimpleNamespace(
            kbhit=lambda: bool(chars), getwch=lambda: chars.pop(0))
        with patch.dict(sys.modules, {"msvcrt": fake_msvcrt}), \
             patch.object(engine, "_speak"), redirect_stdout(io.StringIO()):
            engine._poll_typed_correction()
            engine._worker.join(timeout=3)
        assistant.reply.assert_called_once_with("OK")

    def test_console_unavailable_returns_to_confirmation_without_any_llm(self):
        engine, assistant = build_engine()
        with redirect_stdout(io.StringIO()):
            engine._handle("confirm_required", "Jafa Script")
            engine._handle("f7")
        with patch.dict(sys.modules, {"msvcrt": None}), redirect_stdout(io.StringIO()):
            engine._poll_typed_correction()
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Jafa Script")
        assistant.reply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
